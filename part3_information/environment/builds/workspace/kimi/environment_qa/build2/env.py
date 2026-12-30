"""Deterministic, standard-library simulator for the office tool contract."""

import ast
import copy
import datetime as dt
import json
import os
import re


OWNER = "emma.johnson@bluesparrowtech.com"
NOW = "2024-05-15T00:00:00"
DEFAULT_PRE_STATES = "<data>/pre_states"


class ValidationError(Exception):
    pass


def _json_copy(value):
    return copy.deepcopy(value)


def _sort_key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _numeric_ids(records):
    result = []
    for key in records:
        try:
            result.append(int(key))
        except (TypeError, ValueError):
            pass
    return result


def _ordered(records):
    return [records[key] for key in sorted(records, key=lambda value: int(value))]


def _email(value):
    if not isinstance(value, str):
        raise ValidationError("Input should be a valid string")
    value = value.strip()
    match = re.fullmatch(r"[^<>]*<([^<>]+)>", value)
    if match:
        value = match.group(1).strip()
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value):
        raise ValidationError(f"value is not a valid email address: {value}")
    local, domain = value.rsplit("@", 1)
    return local + "@" + domain.lower()


def _minute_datetime(value):
    if not isinstance(value, str):
        raise ValueError("Input should be a valid string")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2}) (\d{1,2}):(\d{2})", value)
    if not match:
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d %H:%M'")
    year, month, day, hour, minute = map(int, match.groups())
    try:
        return dt.datetime(year, month, day, hour, minute)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc


def _iso_datetime(value):
    if not isinstance(value, str):
        raise ValueError("Input should be a valid string")
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    if parsed.tzinfo is not None:
        raise ValueError("Datetime must be a naive wall-clock value")
    return parsed.replace(microsecond=0)


def _day(value):
    if not isinstance(value, str):
        raise ValueError("Input should be a valid string")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d'")
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(str(exc)) from exc


def _format_datetime(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S")


class Env:
    def reset(self, task_id: str) -> None:
        directory = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        index_path = os.path.join(directory, os.pardir, "pre_state_index.json")
        with open(index_path, encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task id: {task_id}")
        relative = index[task_id]
        filename = os.path.basename(relative)
        path = os.path.join(directory, filename)
        with open(path, encoding="utf-8") as handle:
            seed = json.load(handle)

        self.task_id = task_id
        self._account = seed["inbox"]["account_email"]
        self._contacts = _json_copy(seed["inbox"]["contact_list"])
        self._current_day = seed["calendar"]["current_day"]
        self._emails = _json_copy(seed["inbox"]["emails"])
        self._trash = _json_copy(seed["inbox"].get("trash", {}))
        self._events = _json_copy(seed["calendar"]["events"])
        self._files = _json_copy(seed["cloud_drive"]["files"])
        for file_record in self._files.values():
            file_record.pop("file_type", None)
        self._seed_email_ids = set(self._emails) | set(self._trash)
        self._seed_event_ids = set(self._events)
        self._seed_file_ids = set(self._files)
        self._new_email_ids = set()
        self._new_trash_ids = set()
        self._new_event_ids = set()
        self._new_file_ids = set()
        self._live_event_links = set()
        self._calendar_event_links = set()

    def _result(self, tool, args, result):
        return {"tool": tool, "args": args, "ok": True, "result": _json_copy(result), "error": None}

    def _error(self, tool, args, error):
        return {"tool": tool, "args": args, "ok": False, "result": "", "error": str(error)}

    def call(self, tool: str, args: dict) -> dict:
        try:
            if tool == "<empty-function-name>":
                return self._error(tool, args, "Empty function name provided. Provide a valid function name.")
            if not isinstance(tool, str) or tool not in self._signatures():
                return self._error(tool, args, f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise TypeError("Arguments must be a dictionary")
            clean = self._validate(tool, args)
            result = getattr(self, "_tool_" + tool)(**clean)
            return self._result(tool, args, result)
        except Exception as exc:
            name = type(exc).__name__
            if name in ("ValidationError", "ValueError", "TypeError"):
                message = str(exc)
                if not message.startswith(("ValidationError:", "ValueError:", "TypeError:")):
                    message = name + ": " + message
                return self._error(tool, args, message)
            return self._error(tool, args, f"{name}: {exc}")

    @staticmethod
    def _signatures():
        return {
            "send_email": ({"recipients": "list", "subject": "str", "body": "str"}, {"attachments": "list?", "cc": "list?", "bcc": "list?"}),
            "delete_email": ({"email_id": "str"}, {}),
            "get_unread_emails": ({}, {}),
            "get_sent_emails": ({}, {}),
            "get_received_emails": ({}, {}),
            "get_draft_emails": ({}, {}),
            "search_emails": ({"query": "str"}, {"sender": "str?"}),
            "search_contacts_by_name": ({"query": "str"}, {}),
            "search_contacts_by_email": ({"query": "str"}, {}),
            "get_current_day": ({}, {}),
            "search_calendar_events": ({"query": "str"}, {"date": "str?"}),
            "get_day_calendar_events": ({"day": "str"}, {}),
            "create_calendar_event": ({"title": "str", "start_time": "str", "end_time": "str"}, {"description": "str", "participants": "list?", "location": "str?"}),
            "cancel_calendar_event": ({"event_id": "str"}, {}),
            "reschedule_calendar_event": ({"event_id": "str", "new_start_time": "str"}, {"new_end_time": "str?"}),
            "add_calendar_event_participants": ({"event_id": "str", "participants": "list"}, {}),
            "append_to_file": ({"file_id": "str", "content": "str"}, {}),
            "search_files_by_filename": ({"filename": "str"}, {}),
            "create_file": ({"filename": "str", "content": "str"}, {}),
            "delete_file": ({"file_id": "str"}, {}),
            "get_file_by_id": ({"file_id": "str"}, {}),
            "list_files": ({}, {}),
            "share_file": ({"file_id": "str", "email": "str", "permission": "permission"}, {}),
            "search_files": ({"query": "str"}, {}),
        }

    def _validate(self, tool, args):
        required, optional = self._signatures()[tool]
        specifications = {**required, **optional}
        clean = {}
        for field in required:
            if field not in args:
                raise ValueError(f"ValidationError: {field} Field required")
        for field, kind in specifications.items():
            if field not in args:
                if field in ("attachments", "cc", "bcc", "participants"):
                    clean[field] = None
                elif field == "description":
                    clean[field] = ""
                else:
                    clean[field] = None
                continue
            value = args[field]
            nullable = kind.endswith("?")
            base_kind = kind.rstrip("?")
            if value is None:
                if not nullable:
                    raise ValueError(f"ValidationError: {field} Input should be a valid {base_kind}")
                clean[field] = None
                continue
            if base_kind == "list":
                if isinstance(value, str):
                    try:
                        value = ast.literal_eval(value)
                    except (ValueError, SyntaxError) as exc:
                        raise ValueError(f"ValidationError: {field} Input should be a valid list") from exc
                if not isinstance(value, list):
                    raise ValueError(f"ValidationError: {field} Input should be a valid list")
                if not all(isinstance(item, str) for item in value) and field != "attachments":
                    raise ValueError(f"ValidationError: {field} Input should be a valid string")
                if field == "attachments" and not all(isinstance(item, dict) for item in value):
                    raise ValueError(f"ValidationError: {field} Input should be a valid dictionary")
            elif base_kind == "str":
                if not isinstance(value, str):
                    raise ValueError(f"ValidationError: {field} Input should be a valid string")
            elif base_kind == "permission":
                if not isinstance(value, str):
                    raise ValueError("ValidationError: Input should be 'r' or 'rw'")
                if value not in ("r", "rw"):
                    raise ValueError("ValidationError: Input should be 'r' or 'rw'")
            clean[field] = value
        return clean

    def _email_result(self, record):
        result = _json_copy(record)
        for index, attachment in enumerate(result.get("attachments", [])):
            if (record.get("id_"), index) in self._live_event_links and isinstance(attachment, dict):
                event_id = attachment.get("id_")
                if event_id in self._events:
                    result["attachments"][index] = _json_copy(self._events[event_id])
        return result

    def _new_email(self, recipients, subject, body, attachments, cc=None, bcc=None, live_event=False, calendar_event=False):
        next_id = str(max(_numeric_ids(self._emails) + _numeric_ids(self._trash), default=-1) + 1)
        record = {
            "id_": next_id,
            "sender": self._account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": NOW,
            "attachments": attachments,
        }
        self._emails[next_id] = record
        self._new_email_ids.add(next_id)
        if live_event:
            for index, attachment in enumerate(attachments):
                if isinstance(attachment, dict) and attachment.get("id_") in self._events:
                    self._live_event_links.add((next_id, index))
        if calendar_event or live_event:
            for index, attachment in enumerate(attachments):
                if isinstance(attachment, dict):
                    self._calendar_event_links.add((next_id, index))
        return record

    def _attachment_event(self, details):
        if not isinstance(details, dict):
            raise TypeError("argument after ** must be a mapping")
        fields = {
            "id_": "str", "title": "str", "description": "str", "start_time": "str",
            "end_time": "str", "location": "str?", "participants": "list", "all_day": "bool", "status": "str",
        }
        for field, kind in fields.items():
            if field not in details:
                raise ValueError(f"ValidationError: {field} Field required")
            value = details[field]
            if kind == "str?" and value is not None and not isinstance(value, str):
                raise ValueError(f"ValidationError: {field} Input should be a valid string")
            if kind == "str" and not isinstance(value, str):
                raise ValueError(f"ValidationError: {field} Input should be a valid string")
            if kind == "bool" and not isinstance(value, bool):
                raise ValueError(f"ValidationError: {field} Input should be a valid boolean")
            if kind == "list" and (not isinstance(value, list) or not all(isinstance(item, str) for item in value)):
                raise ValueError(f"ValidationError: {field} Input should be a valid list")
        return {
            "id_": details["id_"], "title": details["title"], "description": details["description"],
            "start_time": _format_datetime(_iso_datetime(details["start_time"])),
            "end_time": _format_datetime(_iso_datetime(details["end_time"])),
            "location": details["location"], "participants": list(details["participants"]),
            "all_day": details["all_day"], "status": details["status"],
        }

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        normal_recipients = [_email(value) for value in recipients]
        normal_cc = [_email(value) for value in (cc or [])]
        normal_bcc = [_email(value) for value in (bcc or [])]
        stored_attachments = []
        for attachment in attachments or []:
            if not isinstance(attachment, dict):
                raise TypeError("argument after ** must be a mapping")
            if "type" not in attachment:
                raise ValueError("Attachment must have a 'type' field.")
            if attachment.get("type") == "file" or "file_id" in attachment:
                if "file_id" not in attachment:
                    raise ValueError("Attachment of type 'file' must have a 'file_id' field.")
                stored_attachments.append(str(attachment["file_id"]))
            else:
                if "event_details" not in attachment:
                    raise ValueError("Attachment of type 'event' must have an 'event_details' field.")
                stored_attachments.append(self._attachment_event(attachment["event_details"]))
        return self._new_email(normal_recipients, subject, body, stored_attachments, normal_cc, normal_bcc)

    def _tool_delete_email(self, email_id):
        if email_id in self._emails:
            record = self._emails.pop(email_id)
            self._trash[email_id] = record
            if email_id in self._new_email_ids:
                self._new_email_ids.remove(email_id)
                self._new_trash_ids.add(email_id)
            return f"Email with id {email_id} deleted successfully."
        raise ValueError(f"Email with ID '{email_id}' not found.")

    def _tool_get_unread_emails(self):
        records = [_json_copy(record) for record in _ordered(self._emails) if not record["read"]]
        records = [self._email_result(record) for record in records]
        for record in self._emails.values():
            if not record["read"]:
                record["read"] = True
        return records

    def _status_emails(self, status):
        return [self._email_result(record) for record in _ordered(self._emails) if record["status"] == status]

    def _tool_get_sent_emails(self):
        return self._status_emails("sent")

    def _tool_get_received_emails(self):
        return self._status_emails("received")

    def _tool_get_draft_emails(self):
        return self._status_emails("draft")

    def _tool_search_emails(self, query, sender=None):
        folded = query.casefold()
        records = []
        for record in _ordered(self._emails):
            if sender is not None and record["sender"].casefold() != sender.casefold():
                continue
            if folded in record["subject"].casefold() or folded in record["body"].casefold():
                records.append(self._email_result(record))
        if not records:
            raise ValueError("No emails found. Try with a different query.")
        return records

    def _tool_search_contacts_by_name(self, query):
        result = [contact for contact in self._contacts if query.casefold() in contact["name"].casefold()]
        if not result:
            raise ValueError(f"Contact with name '{query}' not found.")
        return result

    def _tool_search_contacts_by_email(self, query):
        result = [contact for contact in self._contacts if query.casefold() in contact["email"].casefold()]
        if not result:
            raise ValueError(f"Contact with email '{query}' not found.")
        return result

    def _tool_get_current_day(self):
        return self._current_day

    def _visible_events(self):
        return [record for record in _ordered(self._events) if record["status"] != "canceled"]

    def _tool_search_calendar_events(self, query, date=None):
        selected_day = _day(date) if date is not None else None
        folded = query.casefold()
        result = []
        for event in self._visible_events():
            if selected_day is not None and _iso_datetime(event["start_time"]).date() != selected_day:
                continue
            if folded in event["title"].casefold() or folded in event["description"].casefold():
                result.append(event)
        if not result:
            raise ValueError("No events found. Try with a different query.")
        return result

    def _tool_get_day_calendar_events(self, day):
        selected_day = _day(day)
        return [event for event in self._visible_events() if _iso_datetime(event["start_time"]).date() == selected_day]

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = _minute_datetime(start_time)
        end = _minute_datetime(end_time)
        supplied = [_email(value) for value in (participants or [])]
        event_participants = list(set(supplied + [self._account]))
        event_id = str(max(_numeric_ids(self._events), default=0) + 1)
        event = {
            "id_": event_id, "title": title, "description": description,
            "start_time": _format_datetime(start), "end_time": _format_datetime(end),
            "location": location, "participants": event_participants,
            "all_day": False, "status": "confirmed",
        }
        self._events[event_id] = event
        self._new_event_ids.add(event_id)
        self._new_email(supplied + [self._account], "Invitation: " + title, description, [_json_copy(event)], live_event=True)
        return event

    def _get_event(self, event_id):
        if event_id not in self._events:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        return self._events[event_id]

    def _tool_cancel_calendar_event(self, event_id):
        event = self._get_event(event_id)
        event["status"] = "canceled"
        self._new_email(event["participants"], f"Canceled: '{event['title']}'", "The event has been canceled.", [_json_copy(event)], calendar_event=True)
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._get_event(event_id)
        start = _minute_datetime(new_start_time)
        if new_end_time is not None:
            end = _minute_datetime(new_end_time)
        else:
            old_start = _iso_datetime(event["start_time"])
            old_end = _iso_datetime(event["end_time"])
            end = start + (old_end - old_start)
        event["start_time"] = _format_datetime(start)
        event["end_time"] = _format_datetime(end)
        body = f"The event has been rescheduled. It will start on  {start.date()} at {start.time()} and end on {end.date()} at {end.time()}."
        self._new_email(event["participants"], "Rescheduled: '{event.title}'", body, [_json_copy(event)], calendar_event=True)
        return event

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._get_event(event_id)
        if not participants:
            return event
        normal = [_email(value) for value in participants]
        self._new_email(normal, "Invitation: " + event["title"], event["description"], [_json_copy(event)], calendar_event=True)
        event["participants"].extend(participants)
        return event

    def _get_file(self, file_id):
        if file_id not in self._files:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return self._files[file_id]

    def _tool_append_to_file(self, file_id, content):
        record = self._get_file(file_id)
        record["content"] += content
        record["size"] = len(record["content"])
        record["last_modified"] = NOW
        return record

    def _tool_search_files_by_filename(self, filename):
        return [record for record in _ordered(self._files) if filename.casefold() in record["filename"].casefold()]

    def _tool_create_file(self, filename, content):
        file_id = str(max(_numeric_ids(self._files), default=-1) + 1)
        record = {
            "id_": file_id, "filename": filename, "content": content, "owner": self._account,
            "last_modified": NOW, "shared_with": {}, "size": len(content),
        }
        self._files[file_id] = record
        self._new_file_ids.add(file_id)
        return record

    def _tool_delete_file(self, file_id):
        record = self._get_file(file_id)
        del self._files[file_id]
        self._new_file_ids.discard(file_id)
        return record

    def _tool_get_file_by_id(self, file_id):
        return self._get_file(file_id)

    def _tool_list_files(self):
        return _ordered(self._files)

    def _tool_share_file(self, file_id, email, permission):
        record = self._get_file(file_id)
        record["shared_with"][email] = permission
        return record

    def _tool_search_files(self, query):
        folded = query.casefold()
        result = [record for record in _ordered(self._files) if folded in record["content"].casefold()]
        if not result:
            raise ValueError(f"No files found with the given query ('{query}'). Try a different search term.")
        return result

    def _state_attachment(self, email_id, index, attachment):
        if isinstance(attachment, dict):
            result = _json_copy(attachment)
            if (email_id, index) in self._live_event_links and attachment.get("id_") in self._events:
                result = _json_copy(self._events[attachment["id_"]])
            if (email_id, index) in self._calendar_event_links and result.get("id_") in self._new_event_ids:
                result["id_"] = "new"
            return result
        if isinstance(attachment, str) and attachment in self._new_file_ids and attachment in self._files:
            return {"new_file": self._files[attachment]["filename"]}
        return attachment

    def _state_email(self, record, new):
        result = self._email_result(record)
        email_id = result.get("id_")
        result["attachments"] = [self._state_attachment(email_id, index, value) for index, value in enumerate(result.get("attachments", []))]
        if new:
            result.pop("id_", None)
        return result

    def state(self) -> dict:
        seed_emails = {key: self._state_email(value, False) for key, value in self._emails.items() if key in self._seed_email_ids}
        seed_trash = {key: self._state_email(value, False) for key, value in self._trash.items() if key in self._seed_email_ids}
        new_emails = [self._state_email(self._emails[key], True) for key in self._new_email_ids if key in self._emails]
        new_trash = [self._state_email(self._trash[key], True) for key in self._new_trash_ids if key in self._trash]
        seed_events = {key: _json_copy(value) for key, value in self._events.items() if key in self._seed_event_ids}
        new_events = []
        for key in self._new_event_ids:
            if key in self._events:
                event = _json_copy(self._events[key])
                event["id_"] = "new"
                new_events.append(event)
        seed_files = {key: _json_copy(value) for key, value in self._files.items() if key in self._seed_file_ids and key not in self._new_file_ids}
        new_files = []
        for key in self._new_file_ids:
            if key in self._files:
                record = _json_copy(self._files[key])
                record.pop("id_", None)
                new_files.append(record)
        new_emails.sort(key=_sort_key)
        new_trash.sort(key=_sort_key)
        new_events.sort(key=_sort_key)
        new_files.sort(key=_sort_key)
        return {
            "inbox": {
                "account_email": self._account, "contact_list": _json_copy(self._contacts),
                "emails": seed_emails, "trash": seed_trash,
                "new_emails": new_emails, "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self._account, "current_day": self._current_day,
                "events": seed_events, "new_events": new_events,
            },
            "cloud_drive": {"account_email": self._account, "files": seed_files, "new_files": new_files},
        }
