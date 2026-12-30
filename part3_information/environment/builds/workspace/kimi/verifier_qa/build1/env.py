"""Deterministic, standard-library-only office tool simulator."""

import copy
import json
import os
import re
from datetime import datetime
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
OWNER = "emma.johnson@bluesparrowtech.com"


class Env:
    def __init__(self):
        self._state_data = None
        self._new_email_ids = []
        self._new_trash_ids = []
        self._new_event_ids = []
        self._new_file_ids = []
        self._created_file_names = {}

    def reset(self, task_id: str) -> None:
        self._state_data = None
        self._new_email_ids = []
        self._new_trash_ids = []
        self._new_event_ids = []
        self._new_file_ids = []
        self._created_file_names = {}
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = root.parent / relative
            with path.open(encoding="utf-8") as handle:
                self._state_data = json.load(handle)
        except Exception:
            self._state_data = None

    def state(self) -> dict:
        if self._state_data is None:
            return {}
        result = copy.deepcopy(self._state_data)
        inbox = result["inbox"]
        calendar = result["calendar"]
        drive = result["cloud_drive"]

        new_emails = [self._canonical_email(inbox["emails"][key]) for key in self._new_email_ids
                      if key in inbox["emails"]]
        new_trash = [self._canonical_email(inbox["trash"][key]) for key in self._new_trash_ids
                     if key in inbox["trash"]]
        inbox["new_emails"] = sorted(new_emails, key=self._sort_key)
        inbox["new_trash"] = sorted(new_trash, key=self._sort_key)

        new_events = []
        for key in self._new_event_ids:
            if key in calendar["events"]:
                event = copy.deepcopy(calendar["events"][key])
                event["id_"] = "new"
                new_events.append(event)
        calendar["new_events"] = sorted(new_events, key=self._sort_key)

        new_files = []
        for key in self._new_file_ids:
            if key in drive["files"]:
                file = copy.deepcopy(drive["files"][key])
                file.pop("id_", None)
                new_files.append(file)
        drive["new_files"] = sorted(new_files, key=self._sort_key)
        for key in self._new_email_ids:
            inbox["emails"].pop(key, None)
        for key in self._new_event_ids:
            calendar["events"].pop(key, None)
        for key in self._new_file_ids:
            drive["files"].pop(key, None)
        return result

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if self._state_data is None:
                raise ValueError("Environment is not reset or the pre-state could not be loaded.")
            if not isinstance(tool, str) or tool not in self._schemas():
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            self._validate(tool, args)
            result = getattr(self, "_" + tool)(**args)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    @staticmethod
    def _sort_key(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    @property
    def _now(self):
        return self._state_data["calendar"]["current_day"] + "T00:00:00"

    @staticmethod
    def _address(value):
        match = re.fullmatch(r"\s*[^<>]*<([^<>\s]+)>\s*", value)
        if match:
            return match.group(1)
        return value.strip()

    @staticmethod
    def _next_id(objects):
        numbers = [int(key) for key in objects if str(key).isdigit()]
        return str(max(numbers, default=-1) + 1)

    @staticmethod
    def _day(value, field="day"):
        if not isinstance(value, str):
            raise ValueError(f"{field} must be a string in YYYY-MM-DD format.")
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(f"{field} must be a valid date in YYYY-MM-DD format.") from exc

    @staticmethod
    def _date_time(value, field):
        if not isinstance(value, str):
            raise ValueError(f"{field} must be a string in YYYY-MM-DD HH:MM format.")
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ValueError(f"{field} must be a valid time in YYYY-MM-DD HH:MM format.") from exc

    @staticmethod
    def _unique(values):
        result = []
        seen = set()
        for value in values:
            folded = value.casefold()
            if folded not in seen:
                seen.add(folded)
                result.append(value)
        return result

    def _canonical_email(self, email):
        result = copy.deepcopy(email)
        result.pop("id_", None)
        attachments = []
        for attachment in result.get("attachments", []):
            if isinstance(attachment, str) and attachment in self._created_file_names:
                attachments.append({"new_file": self._created_file_names[attachment]})
            elif isinstance(attachment, dict) and attachment.get("id_") in self._new_event_ids:
                event = copy.deepcopy(attachment)
                event["id_"] = "new"
                attachments.append(event)
            else:
                attachments.append(attachment)
        result["attachments"] = attachments
        return result

    def _new_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        inbox = self._state_data["inbox"]
        key = self._next_id({**inbox["emails"], **inbox["trash"]})
        email = {
            "id_": key,
            "sender": inbox["account_email"],
            "recipients": list(recipients),
            "subject": subject,
            "body": body,
            "attachments": copy.deepcopy(attachments or []),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "timestamp": self._now,
            "status": "sent",
            "read": True,
        }
        inbox["emails"][key] = email
        self._new_email_ids.append(key)
        return email

    def _invitation(self, event, recipients, subject_prefix="Invitation"):
        bodies = {
            "Cancellation": f"The event '{event['title']}' has been canceled.",
            "Reschedule": f"The event '{event['title']}' has been rescheduled.",
        }
        return self._new_email(
            recipients,
            f"{subject_prefix}: {event['title']}",
            event["description"] if subject_prefix == "Invitation" else bodies[subject_prefix],
            [event],
        )

    def _send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = [self._address(value) for value in recipients]
        cc = [self._address(value) for value in (cc or [])]
        bcc = [self._address(value) for value in (bcc or [])]
        resolved = []
        files = self._state_data["cloud_drive"]["files"]
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file" and isinstance(attachment.get("file_id"), str):
                key = attachment["file_id"]
                if key not in files:
                    raise ValueError(f"File {key} does not exist.")
                resolved.append(key)
            elif kind == "event" and isinstance(attachment.get("event_details"), dict):
                resolved.append(copy.deepcopy(attachment["event_details"]))
            else:
                raise ValueError("Each attachment must be a valid file or event attachment.")
        return self._new_email(recipients, subject, body, resolved, cc, bcc)

    def _delete_email(self, email_id):
        inbox = self._state_data["inbox"]
        if email_id not in inbox["emails"]:
            raise ValueError(f"Email {email_id} does not exist in the inbox.")
        email = inbox["emails"].pop(email_id)
        inbox["trash"][email_id] = email
        if email_id in self._new_email_ids:
            self._new_email_ids.remove(email_id)
            self._new_trash_ids.append(email_id)
        return email

    def _email_groups(self, status=None, unread=False):
        emails = []
        for key, email in self._state_data["inbox"]["emails"].items():
            if status is not None and email.get("status") != status:
                continue
            if unread and email.get("read"):
                continue
            emails.append((key, email))
        emails.sort(key=lambda pair: int(pair[0]) if pair[0].isdigit() else pair[0])
        if unread:
            for _, email in emails:
                email["read"] = True
        return [copy.deepcopy(email) for _, email in emails]

    def _get_unread_emails(self):
        return self._email_groups(unread=True)

    def _get_sent_emails(self):
        return self._email_groups("sent")

    def _get_received_emails(self):
        return self._email_groups("received")

    def _get_draft_emails(self):
        return self._email_groups("draft")

    def _search_emails(self, query, sender=None):
        folded = query.casefold()
        sender_folded = sender.casefold() if sender is not None else None
        result = []
        for key, email in self._state_data["inbox"]["emails"].items():
            if folded not in (email.get("subject", "") + "\n" + email.get("body", "")).casefold():
                continue
            if sender_folded is not None and email.get("sender", "").casefold() != sender_folded:
                continue
            result.append((key, email))
        result.sort(key=lambda pair: int(pair[0]) if pair[0].isdigit() else pair[0])
        return [copy.deepcopy(email) for _, email in result]

    def _search_contacts_by_name(self, query):
        return [copy.deepcopy(contact) for contact in self._state_data["inbox"]["contact_list"]
                if query.casefold() in contact.get("name", "").casefold()]

    def _search_contacts_by_email(self, query):
        return [copy.deepcopy(contact) for contact in self._state_data["inbox"]["contact_list"]
                if query.casefold() in contact.get("email", "").casefold()]

    def _get_current_day(self):
        return self._state_data["calendar"]["current_day"]

    def _active_events(self):
        events = [(key, event) for key, event in self._state_data["calendar"]["events"].items()
                  if event.get("status") != "canceled"]
        events.sort(key=lambda pair: (pair[1].get("start_time", ""), pair[0]))
        return events

    def _search_calendar_events(self, query, date=None):
        folded = query.casefold()
        selected_day = self._day(date, "date") if date is not None else None
        result = []
        for _, event in self._active_events():
            if folded not in (event.get("title", "") + "\n" + event.get("description", "")).casefold():
                continue
            if selected_day is not None and event["start_time"][:10] != date:
                continue
            result.append(copy.deepcopy(event))
        return result

    def _get_day_calendar_events(self, day):
        self._day(day)
        return [copy.deepcopy(event) for _, event in self._active_events()
                if event["start_time"][:10] == day]

    def _create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = self._date_time(start_time, "start_time")
        end = self._date_time(end_time, "end_time")
        if end <= start:
            raise ValueError("end_time must be after start_time.")
        owner = self._state_data["calendar"]["account_email"]
        invitees = self._unique([self._address(value) for value in (participants or [])] + [owner])
        calendar = self._state_data["calendar"]
        key = self._next_id(calendar["events"])
        event = {
            "id_": key,
            "title": title,
            "description": description,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": location,
            "participants": invitees,
            "all_day": False,
            "status": "confirmed",
        }
        calendar["events"][key] = event
        self._new_event_ids.append(key)
        self._invitation(event, invitees)
        return event

    def _cancel_calendar_event(self, event_id):
        events = self._state_data["calendar"]["events"]
        if event_id not in events:
            raise ValueError(f"Calendar event {event_id} does not exist.")
        event = events[event_id]
        event["status"] = "canceled"
        self._invitation(event, event["participants"], "Cancellation")
        return event

    def _reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        events = self._state_data["calendar"]["events"]
        if event_id not in events:
            raise ValueError(f"Calendar event {event_id} does not exist.")
        event = events[event_id]
        start = self._date_time(new_start_time, "new_start_time")
        if new_end_time is None:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            end = start + (old_end - old_start)
        else:
            end = self._date_time(new_end_time, "new_end_time")
        if end <= start:
            raise ValueError("new_end_time must be after new_start_time.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._invitation(event, event["participants"], "Reschedule")
        return event

    def _add_calendar_event_participants(self, event_id, participants):
        events = self._state_data["calendar"]["events"]
        if event_id not in events:
            raise ValueError(f"Calendar event {event_id} does not exist.")
        event = events[event_id]
        existing = {value.casefold() for value in event["participants"]}
        added = []
        for participant in participants:
            if participant.casefold() not in existing:
                existing.add(participant.casefold())
                event["participants"].append(participant)
                added.append(participant)
        if added:
            self._invitation(event, added)
        return event

    def _append_to_file(self, file_id, content):
        files = self._state_data["cloud_drive"]["files"]
        if file_id not in files:
            raise ValueError(f"File {file_id} does not exist.")
        file = files[file_id]
        file["content"] += content
        file["last_modified"] = self._now
        file["size"] = len(file["content"])
        return file

    def _search_files_by_filename(self, filename):
        folded = filename.casefold()
        return [copy.deepcopy(file) for _, file in self._sorted_files()
                if folded in file.get("filename", "").casefold()]

    def _create_file(self, filename, content):
        drive = self._state_data["cloud_drive"]
        key = self._next_id(drive["files"])
        file = {
            "id_": key,
            "filename": filename,
            "content": content,
            "owner": drive["account_email"],
            "last_modified": self._now,
            "size": len(content),
            "shared_with": {},
        }
        drive["files"][key] = file
        self._new_file_ids.append(key)
        self._created_file_names[key] = filename
        return file

    def _delete_file(self, file_id):
        files = self._state_data["cloud_drive"]["files"]
        if file_id not in files:
            raise ValueError(f"File {file_id} does not exist.")
        return files.pop(file_id)

    def _get_file_by_id(self, file_id):
        files = self._state_data["cloud_drive"]["files"]
        if file_id not in files:
            raise ValueError(f"File {file_id} does not exist.")
        return copy.deepcopy(files[file_id])

    def _sorted_files(self):
        files = list(self._state_data["cloud_drive"]["files"].items())
        files.sort(key=lambda pair: int(pair[0]) if pair[0].isdigit() else pair[0])
        return files

    def _list_files(self):
        return [copy.deepcopy(file) for _, file in self._sorted_files()]

    def _share_file(self, file_id, email, permission):
        files = self._state_data["cloud_drive"]["files"]
        if file_id not in files:
            raise ValueError(f"File {file_id} does not exist.")
        files[file_id]["shared_with"][email] = permission
        return files[file_id]

    def _search_files(self, query):
        folded = query.casefold()
        return [copy.deepcopy(file) for _, file in self._sorted_files()
                if folded in file.get("content", "").casefold()]

    @staticmethod
    def _schemas():
        string = {"type": "string"}
        strings = {"type": "array", "items": string}
        optional_strings = {"anyOf": [strings, {"type": "null"}], "default": None}
        attachments = {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}], "default": None}
        return {
            "send_email": ({"recipients": strings, "subject": string, "body": string,
                            "attachments": attachments, "cc": optional_strings, "bcc": optional_strings},
                           ["recipients", "subject", "body"]),
            "delete_email": ({"email_id": string}, ["email_id"]),
            "get_unread_emails": ({}, []),
            "get_sent_emails": ({}, []),
            "get_received_emails": ({}, []),
            "get_draft_emails": ({}, []),
            "search_emails": ({"query": string, "sender": {"anyOf": [string, {"type": "null"}], "default": None}}, ["query"]),
            "search_contacts_by_name": ({"query": string}, ["query"]),
            "search_contacts_by_email": ({"query": string}, ["query"]),
            "get_current_day": ({}, []),
            "search_calendar_events": ({"query": string, "date": {"anyOf": [string, {"type": "null"}], "default": None}}, ["query"]),
            "get_day_calendar_events": ({"day": string}, ["day"]),
            "create_calendar_event": ({"title": string, "start_time": string, "end_time": string,
                                       "description": dict(string, default=""), "participants": optional_strings,
                                       "location": {"anyOf": [string, {"type": "null"}], "default": None}},
                                      ["title", "start_time", "end_time"]),
            "cancel_calendar_event": ({"event_id": string}, ["event_id"]),
            "reschedule_calendar_event": ({"event_id": string, "new_start_time": string,
                                           "new_end_time": {"anyOf": [string, {"type": "null"}], "default": None}},
                                          ["event_id", "new_start_time"]),
            "add_calendar_event_participants": ({"event_id": string, "participants": strings}, ["event_id", "participants"]),
            "append_to_file": ({"file_id": string, "content": string}, ["file_id", "content"]),
            "search_files_by_filename": ({"filename": string}, ["filename"]),
            "create_file": ({"filename": string, "content": string}, ["filename", "content"]),
            "delete_file": ({"file_id": string}, ["file_id"]),
            "get_file_by_id": ({"file_id": string}, ["file_id"]),
            "list_files": ({}, []),
            "share_file": ({"file_id": string, "email": string, "permission": {"type": "string", "enum": ["r", "rw"]}},
                           ["file_id", "email", "permission"]),
            "search_files": ({"query": string}, ["query"]),
        }

    def _validate(self, tool, args):
        properties, required = self._schemas()[tool]
        for key in required:
            if key not in args:
                raise ValueError(f"Missing required argument: {key}.")
        for key, value in args.items():
            if key not in properties:
                raise ValueError(f"Unexpected argument: {key}.")
            self._validate_value(value, properties[key], key)

    def _validate_value(self, value, schema, field):
        if "$ref" in schema:
            raise ValueError(f"Invalid schema for {field}.")
        if "anyOf" in schema:
            errors = []
            for option in schema["anyOf"]:
                try:
                    self._validate_value(value, option, field)
                    return
                except ValueError as exc:
                    errors.append(str(exc))
            raise ValueError(f"Invalid value for {field}: " + "; ".join(errors))
        kind = schema.get("type")
        valid = ((kind == "string" and isinstance(value, str)) or
                 (kind == "array" and isinstance(value, list)) or
                 (kind == "object" and isinstance(value, dict)) or
                 (kind == "null" and value is None))
        if not valid:
            raise ValueError(f"Argument {field} must have type {kind}.")
        if kind == "array" and "items" in schema:
            for item in value:
                self._validate_value(item, schema["items"], field)
        if "enum" in schema and value not in schema["enum"]:
            raise ValueError(f"Argument {field} must be one of {schema['enum']}.")
