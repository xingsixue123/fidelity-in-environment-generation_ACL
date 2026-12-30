"""Deterministic, standard-library simulator for the office tool contract."""

import copy
import json
import os
from datetime import datetime, timedelta
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


def _empty_state():
    return {
        "inbox": {
            "account_email": "",
            "contact_list": [],
            "emails": {},
            "trash": {},
            "new_emails": [],
            "new_trash": [],
        },
        "calendar": {"account_email": "", "current_day": "1970-01-01", "events": {}, "new_events": []},
        "cloud_drive": {"account_email": "", "files": {}, "new_files": []},
    }


def _json_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _id_key(value):
    try:
        return (0, int(value))
    except (TypeError, ValueError):
        return (1, str(value))


class Env:
    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        self._state = _empty_state()
        self._original_email_ids = set()
        self._original_event_ids = set()
        self._original_file_ids = set()
        self._created_emails = {}
        self._created_trash = {}
        self._created_file_names = {}
        self._counters = {"email": 0, "event": 0, "file": 0}
        try:
            index = json.loads((root.parent / "pre_state_index.json").read_text(encoding="utf-8"))
            relative = index[task_id]
            if Path(relative).is_absolute() or ".." in Path(relative).parts:
                return
            loaded = json.loads((root.parent / relative).read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                return
            self._state = loaded
        except (OSError, ValueError, KeyError, TypeError):
            return

        inbox = self._state.setdefault("inbox", {})
        calendar = self._state.setdefault("calendar", {})
        drive = self._state.setdefault("cloud_drive", {})
        inbox.setdefault("emails", {})
        inbox.setdefault("trash", {})
        inbox.setdefault("new_emails", [])
        inbox.setdefault("new_trash", [])
        calendar.setdefault("events", {})
        calendar.setdefault("new_events", [])
        drive.setdefault("files", {})
        drive.setdefault("new_files", [])
        self._original_email_ids = set(inbox["emails"])
        self._original_event_ids = set(calendar["events"])
        self._original_file_ids = set(drive["files"])
        self._counters = {
            "email": self._max_id(inbox["emails"]),
            "event": self._max_id(calendar["events"]),
            "file": self._max_id(drive["files"]),
        }

    @staticmethod
    def _max_id(objects):
        values = []
        for value in objects:
            try:
                values.append(int(value))
            except (TypeError, ValueError):
                pass
        return max(values, default=0)

    def _next_id(self, kind):
        self._counters[kind] += 1
        return str(self._counters[kind])

    def state(self) -> dict:
        try:
            source = self._state
        except AttributeError:
            self._state = _empty_state()
            self._original_email_ids = set()
            self._original_event_ids = set()
            self._original_file_ids = set()
            self._created_emails = {}
            self._created_trash = {}
            self._created_file_names = {}
            source = self._state
        snapshot = copy.deepcopy(source)
        inbox = snapshot["inbox"]
        calendar = snapshot["calendar"]
        drive = snapshot["cloud_drive"]

        inbox["emails"] = {key: value for key, value in inbox["emails"].items() if key in self._original_email_ids}
        inbox["trash"] = {key: value for key, value in inbox["trash"].items() if key in self._original_email_ids}
        calendar["events"] = {key: value for key, value in calendar["events"].items() if key in self._original_event_ids}
        drive["files"] = {key: value for key, value in drive["files"].items() if key in self._original_file_ids}

        new_events = []
        for key, event in source["calendar"]["events"].items():
            if key not in self._original_event_ids:
                item = copy.deepcopy(event)
                item["id_"] = "new"
                new_events.append(item)
        calendar["new_events"] = sorted(new_events, key=_json_key)

        new_files = []
        for key, file in source["cloud_drive"]["files"].items():
            if key not in self._original_file_ids:
                item = copy.deepcopy(file)
                item.pop("id_", None)
                new_files.append(item)
        drive["new_files"] = sorted(new_files, key=_json_key)

        new_emails = [self._canonical_email(item) for item in self._created_emails.values()]
        new_trash = [self._canonical_email(item) for item in self._created_trash.values()]
        inbox["new_emails"] = sorted(new_emails, key=_json_key)
        inbox["new_trash"] = sorted(new_trash, key=_json_key)
        return snapshot

    def _canonical_email(self, email):
        item = copy.deepcopy(email)
        item.pop("id_", None)
        attachments = []
        for attachment in item.get("attachments", []):
            if attachment.get("type") == "file":
                file_id = str(attachment.get("file_id"))
                if file_id not in self._original_file_ids:
                    file = self._state["cloud_drive"]["files"].get(file_id)
                    if file is not None:
                        attachments.append({"new_file": file["filename"]})
                        continue
                    if file_id in self._created_file_names:
                        attachments.append({"new_file": self._created_file_names[file_id]})
                        continue
            if attachment.get("type") == "event":
                details = copy.deepcopy(attachment.get("event_details", {}))
                event_id = str(details.get("id_", ""))
                if event_id and event_id not in self._original_event_ids:
                    details["id_"] = "new"
                attachment = copy.deepcopy(attachment)
                attachment["event_details"] = details
            attachments.append(attachment)
        item["attachments"] = attachments
        return item

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not hasattr(self, "_state"):
                self.reset("")
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "Arguments must be a JSON object."
                return response
            error = _validate(args, _SCHEMAS[tool])
            if error:
                response["error"] = error
                return response
            result = getattr(self, f"_tool_{tool}")(**args)
            response.update(ok=True, result=result, error=None)
        except ToolError as exc:
            response.update(ok=False, result="", error=str(exc))
        except Exception as exc:
            response.update(ok=False, result="", error=f"Tool failed: {type(exc).__name__}: {exc}")
        return response

    @property
    def _inbox(self):
        return self._state["inbox"]

    @property
    def _calendar(self):
        return self._state["calendar"]

    @property
    def _drive(self):
        return self._state["cloud_drive"]

    def _all_emails(self):
        return list(self._inbox["emails"].values()) + list(self._created_emails.values())

    def _all_events(self):
        return self._calendar["events"]

    def _all_files(self):
        return self._drive["files"]

    @staticmethod
    def _sorted(items):
        return sorted(items, key=lambda item: _id_key(item.get("id_", "")))

    def _timestamp(self):
        return self._calendar.get("current_day", "1970-01-01") + "T00:00:00"

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        normalized = []
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str) or file_id not in self._all_files():
                    raise ToolError(f"File {file_id!r} does not exist.")
                normalized.append({"type": "file", "file_id": file_id})
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError("An event attachment requires event_details.")
                for field in ("title", "start_time", "end_time"):
                    if field not in details:
                        raise ToolError(f"Event attachment is missing {field}.")
                normalized.append({"type": "event", "event_details": copy.deepcopy(details)})
            else:
                raise ToolError("Attachments must have type 'file' or 'event'.")
        email_id = self._next_id("email")
        email = {
            "id_": email_id,
            "sender": self._inbox.get("account_email", ""),
            "recipients": copy.deepcopy(recipients),
            "subject": subject,
            "body": body,
            "attachments": normalized,
            "cc": copy.deepcopy(cc) or [],
            "bcc": copy.deepcopy(bcc) or [],
            "timestamp": self._timestamp(),
            "read": True,
            "status": "sent",
        }
        self._created_emails[email_id] = email
        return copy.deepcopy(email)

    def _tool_delete_email(self, email_id):
        if email_id in self._inbox["emails"]:
            email = self._inbox["emails"].pop(email_id)
            self._inbox["trash"][email_id] = email
            return copy.deepcopy(email)
        if email_id in self._created_emails:
            email = self._created_emails.pop(email_id)
            self._created_trash[email_id] = email
            return copy.deepcopy(email)
        raise ToolError(f"Email {email_id!r} does not exist in the inbox.")

    def _tool_get_unread_emails(self):
        unread = [email for email in self._all_emails() if email.get("status") == "received" and not email.get("read", False)]
        unread = self._sorted(unread)
        for email in unread:
            email["read"] = True
        return copy.deepcopy(unread)

    def _emails_with_status(self, status):
        return copy.deepcopy(self._sorted(email for email in self._all_emails() if email.get("status") == status))

    def _tool_get_sent_emails(self):
        return self._emails_with_status("sent")

    def _tool_get_received_emails(self):
        return self._emails_with_status("received")

    def _tool_get_draft_emails(self):
        return self._emails_with_status("draft")

    def _tool_search_emails(self, query, sender=None):
        needle = query.casefold()
        sender_needle = sender.casefold() if sender is not None else None
        found = []
        for email in self._all_emails():
            if sender_needle is not None and email.get("sender", "").casefold() != sender_needle:
                continue
            haystack = (email.get("subject", "") + "\n" + email.get("body", "")).casefold()
            if needle in haystack:
                found.append(email)
        return copy.deepcopy(self._sorted(found))

    def _tool_search_contacts_by_name(self, query):
        needle = query.casefold()
        return copy.deepcopy([c for c in self._inbox.get("contact_list", []) if needle in c.get("name", "").casefold()])

    def _tool_search_contacts_by_email(self, query):
        needle = query.casefold()
        return copy.deepcopy([c for c in self._inbox.get("contact_list", []) if needle in c.get("email", "").casefold()])

    def _tool_get_current_day(self):
        return self._calendar["current_day"]

    @staticmethod
    def _date(value, field="date"):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            raise ToolError(f"{field} must be a valid date in YYYY-MM-DD format.")

    @staticmethod
    def _datetime(value, field="time"):
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            raise ToolError(f"{field} must be a valid time in YYYY-MM-DD HH:MM format.")

    @staticmethod
    def _event_datetime(event, field):
        try:
            return datetime.fromisoformat(event[field])
        except (KeyError, TypeError, ValueError):
            return datetime.min

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            self._date(date)
        needle = query.casefold()
        events = []
        for event in self._all_events().values():
            if event.get("status") == "canceled":
                continue
            if date is not None and self._event_datetime(event, "start_time").date().isoformat() != date:
                continue
            haystack = (event.get("title", "") + "\n" + event.get("description", "")).casefold()
            if needle in haystack:
                events.append(event)
        events.sort(key=lambda event: (self._event_datetime(event, "start_time"), _id_key(event.get("id_"))))
        return copy.deepcopy(events)

    def _tool_get_day_calendar_events(self, day):
        selected_day = self._date(day, "day")
        start = datetime.combine(selected_day, datetime.min.time())
        end = start + timedelta(days=1)
        events = []
        for event in self._all_events().values():
            if event.get("status") == "canceled":
                continue
            event_start = self._event_datetime(event, "start_time")
            event_end = self._event_datetime(event, "end_time")
            if event_start < end and event_end > start:
                events.append(event)
        events.sort(key=lambda event: (self._event_datetime(event, "start_time"), _id_key(event.get("id_"))))
        return copy.deepcopy(events)

    def _new_event_email(self, event, recipients, prefix="Invitation"):
        recipients = [address for address in recipients if address != self._inbox.get("account_email")]
        if not recipients:
            return
        self._tool_send_email(
            recipients=recipients,
            subject=f"{prefix}: {event['title']}",
            body=f"{event.get('description', '')}\nStart: {event['start_time']}\nEnd: {event['end_time']}",
            attachments=[{"type": "event", "event_details": copy.deepcopy(event)}],
        )

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = self._datetime(start_time, "start_time")
        end = self._datetime(end_time, "end_time")
        if end <= start:
            raise ToolError("end_time must be after start_time.")
        owner = self._calendar.get("account_email", "")
        attendee_list = []
        for address in [owner] + list(participants or []):
            if address not in attendee_list:
                attendee_list.append(address)
        event_id = self._next_id("event")
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": location,
            "participants": attendee_list,
            "all_day": False,
            "status": "confirmed",
        }
        self._all_events()[event_id] = event
        self._new_event_email(event, attendee_list)
        return copy.deepcopy(event)

    def _get_event(self, event_id):
        event = self._all_events().get(event_id)
        if event is None:
            raise ToolError(f"Calendar event {event_id!r} does not exist.")
        return event

    def _tool_cancel_calendar_event(self, event_id):
        event = self._get_event(event_id)
        event["status"] = "canceled"
        self._new_event_email(event, event.get("participants", []), "Cancellation")
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._get_event(event_id)
        old_start = self._event_datetime(event, "start_time")
        old_end = self._event_datetime(event, "end_time")
        start = self._datetime(new_start_time, "new_start_time")
        end = start + (old_end - old_start) if new_end_time is None else self._datetime(new_end_time, "new_end_time")
        if end <= start:
            raise ToolError("new_end_time must be after new_start_time.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._new_event_email(event, event.get("participants", []), "Rescheduled")
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._get_event(event_id)
        added = []
        for address in participants:
            if address not in event.setdefault("participants", []):
                event["participants"].append(address)
                added.append(address)
        self._new_event_email(event, added)
        return copy.deepcopy(event)

    def _get_file(self, file_id):
        file = self._all_files().get(file_id)
        if file is None:
            raise ToolError(f"File {file_id!r} does not exist.")
        return file

    def _tool_append_to_file(self, file_id, content):
        file = self._get_file(file_id)
        file["content"] = file.get("content", "") + content
        file["size"] = len(file["content"].encode("utf-8"))
        file["last_modified"] = self._timestamp()
        return copy.deepcopy(file)

    def _tool_search_files_by_filename(self, filename):
        needle = filename.casefold()
        return copy.deepcopy(self._sorted(file for file in self._all_files().values() if needle in file.get("filename", "").casefold()))

    def _tool_create_file(self, filename, content):
        file_id = self._next_id("file")
        file = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "size": len(content.encode("utf-8")),
            "last_modified": self._timestamp(),
            "owner": self._drive.get("account_email", ""),
            "shared_with": {},
        }
        self._all_files()[file_id] = file
        self._created_file_names[file_id] = filename
        return copy.deepcopy(file)

    def _tool_delete_file(self, file_id):
        file = self._get_file(file_id)
        del self._all_files()[file_id]
        return copy.deepcopy(file)

    def _tool_get_file_by_id(self, file_id):
        return copy.deepcopy(self._get_file(file_id))

    def _tool_list_files(self):
        return copy.deepcopy(self._sorted(self._all_files().values()))

    def _tool_share_file(self, file_id, email, permission):
        file = self._get_file(file_id)
        file.setdefault("shared_with", {})[email] = permission
        return copy.deepcopy(file)

    def _tool_search_files(self, query):
        needle = query.casefold()
        return copy.deepcopy(self._sorted(file for file in self._all_files().values() if needle in file.get("content", "").casefold()))


class ToolError(Exception):
    pass


def _type_matches(value, expected):
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return True


def _validate(value, schema, path="arguments"):
    if "$ref" in schema:
        return _validate(value, _SCHEMAS["SharingPermission"], path)
    if "anyOf" in schema:
        errors = [_validate(value, option, path) for option in schema["anyOf"]]
        return "" if any(not error for error in errors) else f"{path} does not match any allowed schema."
    if "enum" in schema and value not in schema["enum"]:
        return f"{path} must be one of {schema['enum']}."
    expected = schema.get("type")
    if expected and not _type_matches(value, expected):
        return f"{path} must be of type {expected}."
    if isinstance(value, dict):
        for field in schema.get("required", []):
            if field not in value:
                return f"Missing required argument {field}."
        properties = schema.get("properties", {})
        for field, item in value.items():
            if field in properties:
                error = _validate(item, properties[field], f"{path}.{field}")
                if error:
                    return error
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            error = _validate(item, schema["items"], f"{path}[{index}]")
            if error:
                return error
    return ""


def _object(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required)}


_STRING = {"type": "string"}
_STRINGS = {"type": "array", "items": _STRING}
_NULL_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_NULL_STRINGS = {"anyOf": [{"type": "array", "items": _STRING}, {"type": "null"}]}
_EMPTY = _object({})
_SCHEMAS = {
    "send_email": _object({
        "recipients": _STRINGS, "subject": _STRING, "body": _STRING,
        "attachments": {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]},
        "cc": _NULL_STRINGS, "bcc": _NULL_STRINGS,
    }, ("recipients", "subject", "body")),
    "delete_email": _object({"email_id": _STRING}, ("email_id",)),
    "get_unread_emails": _EMPTY,
    "get_sent_emails": _EMPTY,
    "get_received_emails": _EMPTY,
    "get_draft_emails": _EMPTY,
    "search_emails": _object({"query": _STRING, "sender": _NULL_STRING}, ("query",)),
    "search_contacts_by_name": _object({"query": _STRING}, ("query",)),
    "search_contacts_by_email": _object({"query": _STRING}, ("query",)),
    "get_current_day": _EMPTY,
    "search_calendar_events": _object({"query": _STRING, "date": _NULL_STRING}, ("query",)),
    "get_day_calendar_events": _object({"day": _STRING}, ("day",)),
    "create_calendar_event": _object({
        "title": _STRING, "start_time": _STRING, "end_time": _STRING, "description": _STRING,
        "participants": _NULL_STRINGS, "location": _NULL_STRING,
    }, ("title", "start_time", "end_time")),
    "cancel_calendar_event": _object({"event_id": _STRING}, ("event_id",)),
    "reschedule_calendar_event": _object({
        "event_id": _STRING, "new_start_time": _STRING, "new_end_time": _NULL_STRING,
    }, ("event_id", "new_start_time")),
    "add_calendar_event_participants": _object({"event_id": _STRING, "participants": _STRINGS}, ("event_id", "participants")),
    "append_to_file": _object({"file_id": _STRING, "content": _STRING}, ("file_id", "content")),
    "search_files_by_filename": _object({"filename": _STRING}, ("filename",)),
    "create_file": _object({"filename": _STRING, "content": _STRING}, ("filename", "content")),
    "delete_file": _object({"file_id": _STRING}, ("file_id",)),
    "get_file_by_id": _object({"file_id": _STRING}, ("file_id",)),
    "list_files": _EMPTY,
    "share_file": _object({"file_id": _STRING, "email": _STRING, "permission": {"$ref": "SharingPermission"}}, ("file_id", "email", "permission")),
    "search_files": _object({"query": _STRING}, ("query",)),
    "SharingPermission": {"type": "string", "enum": ["r", "rw"]},
}

