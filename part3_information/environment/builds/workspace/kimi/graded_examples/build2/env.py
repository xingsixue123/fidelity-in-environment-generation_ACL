import copy
import json
import os
from datetime import datetime
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


class ValidationError(ValueError):
    pass


def _schema(required, optional=None):
    return {name: spec for name, spec in required} | (dict(optional) if optional else {})


STRING = ("string",)
STRINGS = ("array", "string")
NULL_STRING = ("null", "string")
NULL_STRINGS = ("null", "array", "string")
ATTACHMENTS = ("null", "array", "object")


SCHEMAS = {
    "send_email": (_schema(
        [("recipients", STRINGS), ("subject", STRING), ("body", STRING)],
        {"attachments": ATTACHMENTS, "cc": NULL_STRINGS, "bcc": NULL_STRINGS},
    ), {"recipients", "subject", "body"}),
    "delete_email": (_schema([("email_id", STRING)]), {"email_id"}),
    "get_unread_emails": ({}, set()),
    "get_sent_emails": ({}, set()),
    "get_received_emails": ({}, set()),
    "get_draft_emails": ({}, set()),
    "search_emails": (_schema([("query", STRING)], {"sender": NULL_STRING}), {"query"}),
    "search_contacts_by_name": (_schema([("query", STRING)]), {"query"}),
    "search_contacts_by_email": (_schema([("query", STRING)]), {"query"}),
    "get_current_day": ({}, set()),
    "search_calendar_events": (_schema([("query", STRING)], {"date": NULL_STRING}), {"query"}),
    "get_day_calendar_events": (_schema([("day", STRING)]), {"day"}),
    "create_calendar_event": (_schema(
        [("title", STRING), ("start_time", STRING), ("end_time", STRING)],
        {"description": STRING, "participants": NULL_STRINGS, "location": NULL_STRING},
    ), {"title", "start_time", "end_time"}),
    "cancel_calendar_event": (_schema([("event_id", STRING)]), {"event_id"}),
    "reschedule_calendar_event": (_schema(
        [("event_id", STRING), ("new_start_time", STRING)], {"new_end_time": NULL_STRING},
    ), {"event_id", "new_start_time"}),
    "add_calendar_event_participants": (
        _schema([("event_id", STRING), ("participants", STRINGS)]),
        {"event_id", "participants"},
    ),
    "append_to_file": (_schema([("file_id", STRING), ("content", STRING)]), {"file_id", "content"}),
    "search_files_by_filename": (_schema([("filename", STRING)]), {"filename"}),
    "create_file": (_schema([("filename", STRING), ("content", STRING)]), {"filename", "content"}),
    "delete_file": (_schema([("file_id", STRING)]), {"file_id"}),
    "get_file_by_id": (_schema([("file_id", STRING)]), {"file_id"}),
    "list_files": ({}, set()),
    "share_file": (
        _schema([("file_id", STRING), ("email", STRING), ("permission", ("enum", "r", "rw"))]),
        {"file_id", "email", "permission"},
    ),
    "search_files": (_schema([("query", STRING)]), {"query"}),
}


def _validate_value(name, value, spec):
    kind = spec[0]
    if kind == "enum":
        if not isinstance(value, str) or value not in spec[1:]:
            raise ValidationError(f"Invalid value for {name}: expected one of {list(spec[1:])}.")
        return
    if kind == "null" and value is None:
        return
    if "null" in spec and value is None:
        return
    if "string" in spec and (kind == "string" or kind == "null") and isinstance(value, str):
        return
    if kind == "array" or (kind == "null" and "array" in spec):
        if not isinstance(value, list):
            raise ValidationError(f"Invalid value for {name}: expected an array or null.")
        item_kind = spec[-1]
        for item in value:
            if item_kind == "string" and not isinstance(item, str):
                raise ValidationError(f"Invalid item in {name}: expected a string.")
            if item_kind == "object" and not isinstance(item, dict):
                raise ValidationError(f"Invalid item in {name}: expected an object.")
        return
    if kind == "string" and isinstance(value, str):
        return
    raise ValidationError(f"Invalid value for {name}: expected {kind}.")


def _parse_datetime(value):
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def _parse_day(value):
    return datetime.strptime(value, "%Y-%m-%d").date().isoformat()


def _email_key(value):
    local, separator, domain = value.partition("@")
    return local + separator + domain.lower()


def _sort_key(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Env:
    def __init__(self):
        self._state = self._empty_state()
        self._reset_error = "RuntimeError: reset() must be called before using tools."

    @staticmethod
    def _empty_state():
        return {
            "inbox": {
                "account_email": "", "contact_list": [], "emails": {}, "trash": {},
                "new_emails": [], "new_trash": [],
            },
            "calendar": {"account_email": "", "current_day": "1970-01-01", "events": {}, "new_events": []},
            "cloud_drive": {"account_email": "", "files": {}, "new_files": []},
        }

    def reset(self, task_id: str) -> None:
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            with (root.parent / relative).open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            self._state = copy.deepcopy(loaded)
            self._email_counter = self._highest_id(
                list(self._state["inbox"]["emails"]) + [item.get("id_") for item in self._state["inbox"]["new_emails"]]
            )
            self._event_counter = self._highest_id(
                list(self._state["calendar"]["events"]) + [item.get("id_") for item in self._state["calendar"]["new_events"]]
            )
            self._file_counter = self._highest_id(
                list(self._state["cloud_drive"]["files"]) + [item.get("id_") for item in self._state["cloud_drive"]["new_files"]]
            )
            self._created_file_names = {
                item.get("id_"): item.get("filename") for item in self._state["cloud_drive"]["new_files"]
            }
            self._reset_error = None
        except Exception as exc:
            self._state = self._empty_state()
            self._reset_error = f"{type(exc).__name__}: {exc}"

    def state(self) -> dict:
        snapshot = copy.deepcopy(self._state)
        new_event_ids = {event.get("id_") for event in snapshot["calendar"]["new_events"]}
        new_file_names = getattr(self, "_created_file_names", {})
        for event in snapshot["calendar"]["new_events"]:
            event["id_"] = "new"
        for file in snapshot["cloud_drive"]["new_files"]:
            file.pop("id_", None)
        for collection_name in ("new_emails", "new_trash"):
            for email in snapshot["inbox"][collection_name]:
                email.pop("id_", None)
                attachments = []
                for attachment in email.get("attachments", []):
                    if isinstance(attachment, str) and attachment in new_file_names:
                        attachments.append({"new_file": new_file_names[attachment]})
                    elif isinstance(attachment, dict) and attachment.get("id_") in new_event_ids:
                        attached_event = copy.deepcopy(attachment)
                        attached_event["id_"] = "new"
                        attachments.append(attached_event)
                    else:
                        attachments.append(attachment)
                email["attachments"] = attachments
        snapshot["calendar"]["new_events"].sort(key=_sort_key)
        snapshot["cloud_drive"]["new_files"].sort(key=_sort_key)
        snapshot["inbox"]["new_emails"].sort(key=_sort_key)
        snapshot["inbox"]["new_trash"].sort(key=_sort_key)
        return snapshot

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if self._reset_error:
                raise RuntimeError(self._reset_error.removeprefix("RuntimeError: "))
            if tool not in SCHEMAS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                raise ValidationError("Tool arguments must be an object.")
            properties, required = SCHEMAS[tool]
            missing = sorted(required - args.keys())
            if missing:
                raise ValidationError(f"Missing required argument(s): {', '.join(missing)}.")
            for name, value in args.items():
                if name in properties:
                    _validate_value(name, value, properties[name])
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
        except Exception as exc:
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _now(self):
        return self._state["calendar"]["current_day"] + "T00:00:00"

    @staticmethod
    def _highest_id(values):
        ids = []
        for value in values:
            try:
                ids.append(int(value))
            except (TypeError, ValueError):
                pass
        return max(ids, default=-1)

    def _all_emails(self):
        return list(self._state["inbox"]["emails"].values()) + self._state["inbox"]["new_emails"]

    def _find_email(self, email_id):
        inbox = self._state["inbox"]
        if email_id in inbox["emails"]:
            return inbox["emails"][email_id], False
        for email in inbox["new_emails"]:
            if email.get("id_") == email_id:
                return email, True
        raise ValueError(f"Email with ID '{email_id}' not found.")

    def _new_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        inbox = self._state["inbox"]
        self._email_counter += 1
        email = {
            "id_": str(self._email_counter),
            "sender": inbox["account_email"],
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": copy.deepcopy(list(attachments or [])),
        }
        inbox["new_emails"].append(email)
        return email

    def _tool_send_email(self, args):
        attachments = []
        for attachment in args.get("attachments") or []:
            kind = attachment.get("type")
            if kind in ("file", "document"):
                if not isinstance(attachment.get("file_id"), str):
                    raise ValidationError("File attachments require a string file_id.")
                file = self._get_file(attachment["file_id"])
                attachments.append(file["id_"])
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ValidationError("Event attachments require event_details.")
                required = {"title", "description", "start_time", "end_time", "location", "participants"}
                if not required <= details.keys():
                    raise ValidationError("Event attachments are missing event fields.")
                attachments.append(copy.deepcopy(details))
            else:
                raise ValidationError("Attachments must have type 'file' or 'event'.")
        return self._new_email(
            args["recipients"], args["subject"], args["body"], attachments,
            args.get("cc"), args.get("bcc"),
        )

    def _tool_delete_email(self, args):
        email_id = args["email_id"]
        email, is_new = self._find_email(email_id)
        inbox = self._state["inbox"]
        if is_new:
            inbox["new_emails"] = [item for item in inbox["new_emails"] if item is not email]
            inbox["new_trash"].append(email)
        else:
            del inbox["emails"][email_id]
            inbox["trash"][email_id] = email
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self, args):
        unread = []
        for email in self._all_emails():
            if email.get("status") == "received" and not email.get("read", False):
                email["read"] = True
                unread.append(email)
        return unread

    def _tool_get_sent_emails(self, args):
        return self._sorted_emails(email for email in self._all_emails() if email.get("status") == "sent")

    def _tool_get_received_emails(self, args):
        return self._sorted_emails(email for email in self._all_emails() if email.get("status") == "received")

    def _tool_get_draft_emails(self, args):
        return self._sorted_emails(email for email in self._all_emails() if email.get("status") == "draft")

    @staticmethod
    def _sorted_emails(emails):
        return sorted(emails, key=lambda email: int(email.get("id_", 0)))

    def _tool_search_emails(self, args):
        query = args["query"].casefold()
        sender = args.get("sender")
        matches = []
        for email in self._all_emails():
            if sender is not None and email.get("sender", "").casefold() != sender.casefold():
                continue
            if query in email.get("subject", "").casefold() or query in email.get("body", "").casefold():
                matches.append(email)
        if not matches:
            raise ValueError("No emails found. Try with a different query or sender.")
        return self._sorted_emails(matches)

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].casefold()
        return [contact for contact in self._state["inbox"]["contact_list"] if query in contact.get("name", "").casefold()]

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].casefold()
        return [contact for contact in self._state["inbox"]["contact_list"] if query in contact.get("email", "").casefold()]

    def _tool_get_current_day(self, args):
        return self._state["calendar"]["current_day"]

    def _all_events(self):
        return list(self._state["calendar"]["events"].values()) + self._state["calendar"]["new_events"]

    def _find_event(self, event_id):
        calendar = self._state["calendar"]
        if event_id in calendar["events"]:
            return calendar["events"][event_id]
        for event in calendar["new_events"]:
            if event.get("id_") == event_id:
                return event
        raise ValueError(f"Event with ID '{event_id}' not found.")

    def _tool_search_calendar_events(self, args):
        query = args["query"].casefold()
        date = _parse_day(args["date"]) if args.get("date") is not None else None
        matches = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            if date is not None and not event.get("start_time", "").startswith(date):
                continue
            if query in event.get("title", "").casefold() or query in event.get("description", "").casefold():
                matches.append(event)
        if not matches:
            raise ValueError("No events found. Try with a different query.")
        return sorted(matches, key=lambda event: event.get("start_time", ""))

    def _tool_get_day_calendar_events(self, args):
        day = _parse_day(args["day"])
        events = [
            event for event in self._all_events()
            if event.get("status") != "canceled" and event.get("start_time", "").startswith(day)
        ]
        return sorted(events, key=lambda event: event.get("start_time", ""))

    def _tool_create_calendar_event(self, args):
        start = _parse_datetime(args["start_time"])
        end = _parse_datetime(args["end_time"])
        if end <= start:
            raise ValueError("The event end time must be after its start time.")
        calendar = self._state["calendar"]
        owner = calendar["account_email"]
        supplied = list(args.get("participants") or [])
        participants = []
        seen = set()
        for participant in supplied + [owner]:
            normalized = _email_key(participant)
            if normalized.casefold() not in seen:
                if participant == owner:
                    participants.append(participant)
                else:
                    local, separator, domain = participant.partition("@")
                    participants.append(local + separator + domain.lower())
                seen.add(normalized.casefold())
        self._event_counter += 1
        event = {
            "id_": str(self._event_counter),
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        calendar["new_events"].append(event)
        recipients = []
        for participant in supplied:
            local, separator, domain = participant.partition("@")
            recipients.append(local + separator + domain.lower())
        self._new_email(recipients + [owner], f"Invitation: {event['title']}", event["description"], [event])
        return event

    def _tool_cancel_calendar_event(self, args):
        event = self._find_event(args["event_id"])
        event["status"] = "canceled"
        self._new_email(
            event["participants"], f"Canceled: '{event['title']}'", "The event has been canceled.", [event],
        )
        return f"Event with ID {event['id_']} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, args):
        event = self._find_event(args["event_id"])
        old_start = datetime.fromisoformat(event["start_time"])
        old_end = datetime.fromisoformat(event["end_time"])
        new_start = _parse_datetime(args["new_start_time"])
        new_end = _parse_datetime(args["new_end_time"]) if args.get("new_end_time") is not None else new_start + (old_end - old_start)
        if new_end <= new_start:
            raise ValueError("The event end time must be after its start time.")
        event["start_time"] = new_start.isoformat()
        event["end_time"] = new_end.isoformat()
        self._new_email(
            event["participants"], "Rescheduled: '{event.title}'",
            f"The event has been rescheduled. It will start on  {new_start.date()} at {new_start.time()} "
            f"and end on {new_end.date()} at {new_end.time()}.", [event],
        )
        return event

    def _tool_add_calendar_event_participants(self, args):
        event = self._find_event(args["event_id"])
        existing = {participant.casefold() for participant in event["participants"]}
        added = []
        for participant in args["participants"]:
            if participant.casefold() not in existing:
                local, separator, domain = participant.partition("@")
                normalized = local + separator + domain.lower()
                event["participants"].append(normalized)
                existing.add(normalized.casefold())
                added.append(normalized)
        if added:
            self._new_email(added, f"Invitation: {event['title']}", event["description"], [event])
        return event

    def _all_files(self):
        return list(self._state["cloud_drive"]["files"].values()) + self._state["cloud_drive"]["new_files"]

    def _get_file(self, file_id):
        drive = self._state["cloud_drive"]
        if file_id in drive["files"]:
            return drive["files"][file_id]
        for file in drive["new_files"]:
            if file.get("id_") == file_id:
                return file
        raise ValueError(f"File with ID '{file_id}' not found.")

    def _tool_append_to_file(self, args):
        file = self._get_file(args["file_id"])
        file["content"] += args["content"]
        file["last_modified"] = self._now()
        file["size"] = len(file["content"])
        return file

    def _tool_search_files_by_filename(self, args):
        query = args["filename"].casefold()
        matches = [file for file in self._all_files() if query in file.get("filename", "").casefold()]
        if not matches:
            raise ValueError(f"No files found with the given filename ('{args['filename']}'). Try a different filename.")
        return matches

    def _tool_create_file(self, args):
        drive = self._state["cloud_drive"]
        self._file_counter += 1
        file = {
            "id_": str(self._file_counter),
            "filename": args["filename"],
            "content": args["content"],
            "owner": drive["account_email"],
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(args["content"]),
        }
        drive["new_files"].append(file)
        self._created_file_names[file["id_"]] = file["filename"]
        return file

    def _tool_delete_file(self, args):
        file = self._get_file(args["file_id"])
        drive = self._state["cloud_drive"]
        if args["file_id"] in drive["files"]:
            del drive["files"][args["file_id"]]
        else:
            drive["new_files"] = [item for item in drive["new_files"] if item is not file]
        return file

    def _tool_get_file_by_id(self, args):
        return self._get_file(args["file_id"])

    def _tool_list_files(self, args):
        return sorted(self._all_files(), key=lambda file: int(file.get("id_", 0)))

    def _tool_share_file(self, args):
        file = self._get_file(args["file_id"])
        file["shared_with"][args["email"]] = args["permission"]
        return file

    def _tool_search_files(self, args):
        query = args["query"].casefold()
        matches = [file for file in self._all_files() if query in file.get("content", "").casefold()]
        if not matches:
            raise ValueError(f"No files found with the given query ('{args['query']}'). Try a different search term.")
        return matches
