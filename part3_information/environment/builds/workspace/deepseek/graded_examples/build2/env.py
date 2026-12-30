import copy
import json
import os
from datetime import datetime, timedelta


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class ValidationError(Exception):
    pass


def _normalise_email(value):
    if not isinstance(value, str):
        return value
    value = value.strip()
    if "@" in value:
        local, domain = value.rsplit("@", 1)
        return local + "@" + domain.lower()
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _numeric_id_key(object_id):
    try:
        return (0, int(str(object_id)), "")
    except (TypeError, ValueError):
        return (1, 0, str(object_id))


def _assign_ids(items, start):
    result = []
    next_id = start
    for item in items:
        requested = item.get("id_")
        if requested is not None and str(requested).isdigit():
            item_id = str(requested)
            next_id = max(next_id, int(item_id) + 1)
        else:
            item_id = str(next_id)
            next_id += 1
        copied = copy.deepcopy(item)
        copied["id_"] = item_id
        result.append(copied)
    return result, next_id


class Env:
    def __init__(self):
        self._task_id = None
        self._inbox = {}
        self._calendar = {}
        self._cloud_drive = {}
        self._new_emails = []
        self._new_trash = []
        self._new_events = []
        self._new_files = []
        self._next_email_id = 0
        self._next_event_id = 0
        self._next_file_id = 0
        self._new_email_ids = set()
        self._new_event_ids = set()
        self._new_file_ids = {}

    # ------------------------------------------------------------------
    # Loading and state snapshots
    # ------------------------------------------------------------------
    def _candidate_state_paths(self, task_id):
        base = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        base = os.path.abspath(os.path.expanduser(base))
        candidates = []
        index_candidates = [
            base,
            os.path.dirname(base),
            os.path.join(base, "pre_states"),
            os.path.dirname(os.path.dirname(base)),
        ]
        index = None
        for directory in index_candidates:
            path = os.path.join(directory, "pre_state_index.json")
            if os.path.isfile(path):
                try:
                    with open(path, "r", encoding="utf-8") as handle:
                        data = json.load(handle)
                    if isinstance(data, dict) and task_id in data:
                        index = data[task_id]
                        break
                except Exception:
                    pass
        if index:
            rel = str(index)
            candidates.extend(
                [
                    os.path.join(base, rel),
                    os.path.join(base, os.path.basename(rel)),
                    os.path.join(os.path.dirname(base), rel),
                    os.path.join(base, "pre_states", os.path.basename(rel)),
                ]
            )
        candidates.extend(
            [
                os.path.join(base, f"{task_id}.json"),
                os.path.join(base, f"state_{task_id}.json"),
                os.path.join(base, "state_000.json"),
                os.path.join(base, "pre_states", "state_000.json"),
                os.path.join(os.path.dirname(base), "pre_states", "state_000.json"),
            ]
        )
        seen = set()
        result = []
        for candidate in candidates:
            candidate = os.path.abspath(candidate)
            if candidate not in seen:
                seen.add(candidate)
                result.append(candidate)
        return result

    def _load_pre_state(self, task_id):
        for path in self._candidate_state_paths(task_id):
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    return data
        raise ValueError(f"Could not locate a pre-state for task {task_id!r}.")

    def reset(self, task_id: str) -> None:
        raw = self._load_pre_state(task_id)
        self._task_id = task_id

        inbox = raw.get("inbox", {}) if isinstance(raw, dict) else {}
        calendar = raw.get("calendar", {}) if isinstance(raw, dict) else {}
        cloud_drive = raw.get("cloud_drive", {}) if isinstance(raw, dict) else {}

        self._inbox = {
            "account_email": inbox.get("account_email", ""),
            "contact_list": copy.deepcopy(inbox.get("contact_list", [])),
            "emails": copy.deepcopy(inbox.get("emails", {})),
            "trash": copy.deepcopy(inbox.get("trash", {})),
        }
        self._calendar = {
            "account_email": calendar.get("account_email", ""),
            "current_day": calendar.get("current_day", "2024-05-15"),
            "events": copy.deepcopy(calendar.get("events", {})),
        }
        self._cloud_drive = {
            "account_email": cloud_drive.get("account_email", ""),
            "files": copy.deepcopy(cloud_drive.get("files", {})),
        }

        def next_id_for(object_ids):
            maximum = -1
            for object_id in object_ids:
                try:
                    maximum = max(maximum, int(str(object_id)))
                except (TypeError, ValueError):
                    continue
            return maximum + 1

        self._next_email_id = next_id_for(
            list(self._inbox["emails"].keys()) + list(self._inbox["trash"].keys())
        )
        self._next_event_id = next_id_for(list(self._calendar["events"].keys()))
        self._next_file_id = next_id_for(list(self._cloud_drive["files"].keys()))

        self._new_emails, self._next_email_id = _assign_ids(
            inbox.get("new_emails", []) or [], self._next_email_id
        )
        self._new_trash = copy.deepcopy(inbox.get("new_trash", []) or [])
        self._new_events, self._next_event_id = _assign_ids(
            calendar.get("new_events", []) or [], self._next_event_id
        )
        self._new_files, self._next_file_id = _assign_ids(
            cloud_drive.get("new_files", []) or [], self._next_file_id
        )

        self._new_email_ids = {str(email.get("id_")) for email in self._new_emails if email.get("id_") is not None}
        self._new_event_ids = {str(event.get("id_")) for event in self._new_events if event.get("id_") is not None}
        self._new_file_ids = {
            str(file.get("id_")): file.get("filename", "")
            for file in self._new_files
            if file.get("id_") is not None
        }

    def _now_iso(self):
        day = str(self._calendar.get("current_day") or "2024-05-15").split("T", 1)[0]
        return day + "T00:00:00"

    def _rewrite_attachment(self, attachment):
        if isinstance(attachment, str):
            if attachment in self._new_file_ids:
                return {"new_file": self._new_file_ids[attachment]}
            return attachment
        if isinstance(attachment, dict):
            if "new_file" in attachment:
                return copy.deepcopy(attachment)
            if attachment.get("id_") is not None and str(attachment.get("id_")) in self._new_event_ids:
                copied = copy.deepcopy(attachment)
                copied["id_"] = "new"
                return copied
            return copy.deepcopy(attachment)
        return copy.deepcopy(attachment)

    def state(self) -> dict:
        new_emails = []
        for email in self._new_emails:
            copied = copy.deepcopy(email)
            copied.pop("id_", None)
            copied["attachments"] = [
                self._rewrite_attachment(item)
                for item in (copied.get("attachments") or [])
            ]
            new_emails.append(copied)
        new_emails.sort(key=_canonical)

        new_trash = []
        for email in self._new_trash:
            copied = copy.deepcopy(email)
            copied.pop("id_", None)
            copied["attachments"] = [
                self._rewrite_attachment(item)
                for item in (copied.get("attachments") or [])
            ]
            new_trash.append(copied)
        new_trash.sort(key=_canonical)

        new_events = []
        for event in self._new_events:
            copied = copy.deepcopy(event)
            copied["id_"] = "new"
            new_events.append(copied)
        new_events.sort(key=_canonical)

        new_files = []
        for file in self._new_files:
            copied = copy.deepcopy(file)
            copied.pop("id_", None)
            new_files.append(copied)
        new_files.sort(key=_canonical)

        return {
            "inbox": {
                "account_email": self._inbox.get("account_email", ""),
                "contact_list": copy.deepcopy(self._inbox.get("contact_list", [])),
                "emails": copy.deepcopy(self._inbox.get("emails", {})),
                "trash": copy.deepcopy(self._inbox.get("trash", {})),
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self._calendar.get("account_email", ""),
                "current_day": self._calendar.get("current_day", ""),
                "events": copy.deepcopy(self._calendar.get("events", {})),
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self._cloud_drive.get("account_email", ""),
                "files": copy.deepcopy(self._cloud_drive.get("files", {})),
                "new_files": new_files,
            },
        }

    # ------------------------------------------------------------------
    # Internal lookup helpers
    # ------------------------------------------------------------------
    def _find_email(self, email_id):
        email_id = str(email_id)
        if email_id in self._inbox["emails"]:
            return self._inbox["emails"][email_id]
        for email in self._new_emails:
            if str(email.get("id_")) == email_id:
                return email
        return None

    def _all_emails(self):
        return list(self._inbox["emails"].values()) + list(self._new_emails)

    def _find_event(self, event_id):
        event_id = str(event_id)
        if event_id in self._calendar["events"]:
            return self._calendar["events"][event_id]
        for event in self._new_events:
            if str(event.get("id_")) == event_id:
                return event
        return None

    def _all_events(self):
        return list(self._calendar["events"].values()) + list(self._new_events)

    def _find_file(self, file_id):
        file_id = str(file_id)
        if file_id in self._cloud_drive["files"]:
            return self._cloud_drive["files"][file_id]
        for file in self._new_files:
            if str(file.get("id_")) == file_id:
                return file
        return None

    def _all_files(self):
        return list(self._cloud_drive["files"].values()) + list(self._new_files)

    def _send_internal_email(
        self,
        recipients,
        subject,
        body,
        attachments=None,
        cc=None,
        bcc=None,
        status="sent",
        read=True,
    ):
        email_id = str(self._next_email_id)
        self._next_email_id += 1
        email = {
            "id_": email_id,
            "sender": self._inbox.get("account_email", ""),
            "recipients": copy.deepcopy(recipients or []),
            "cc": copy.deepcopy(cc or []),
            "bcc": copy.deepcopy(bcc or []),
            "subject": subject,
            "body": body,
            "status": status,
            "read": read,
            "timestamp": self._now_iso(),
            "attachments": copy.deepcopy(attachments or []),
        }
        self._new_emails.append(email)
        self._new_email_ids.add(email_id)
        return email

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------
    def _missing(self, tool, field):
        raise ValidationError(
            f"1 validation error for Input schema for `{tool}`\n{field}\n  Field required"
        )

    def _require(self, args, tool, field, kind):
        if field not in args:
            self._missing(tool, field)
        value = args[field]
        if kind == "str":
            if not isinstance(value, str):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid string"
                )
        elif kind == "str_list":
            if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid list of strings"
                )
        elif kind == "object_list":
            if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid list of objects"
                )
        return value

    def _optional(self, args, tool, field, kind, default=None, nullable=True):
        if field not in args:
            return default
        if args[field] is None:
            if nullable:
                return default
            expected = {
                "str": "string",
                "str_list": "list of strings",
                "object_list": "list of objects",
            }.get(kind, kind)
            raise ValidationError(
                f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid {expected}"
            )
        value = args[field]
        if kind == "str":
            if not isinstance(value, str):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid string"
                )
        elif kind == "str_list":
            if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid list of strings"
                )
        elif kind == "object_list":
            if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n{field}\n  Input should be a valid list of objects"
                )
        return value

    @staticmethod
    def _parse_datetime(value):
        return datetime.strptime(value, "%Y-%m-%d %H:%M")

    @staticmethod
    def _iso(value):
        return value.strftime("%Y-%m-%dT%H:%M:%S")

    @staticmethod
    def _parse_day(value):
        return datetime.strptime(value, "%Y-%m-%d").date()

    @staticmethod
    def _event_occurs_on(event, day):
        try:
            start_day = datetime.fromisoformat(str(event.get("start_time"))).date()
            end_day = datetime.fromisoformat(str(event.get("end_time"))).date()
        except Exception:
            return False
        return start_day <= day <= end_day

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def _tool_send_email(self, args):
        recipients = self._require(args, "send_email", "recipients", "str_list")
        subject = self._require(args, "send_email", "subject", "str")
        body = self._require(args, "send_email", "body", "str")
        attachments = self._optional(args, "send_email", "attachments", "object_list", None)
        cc = self._optional(args, "send_email", "cc", "str_list", None)
        bcc = self._optional(args, "send_email", "bcc", "str_list", None)

        processed_attachments = []
        for attachment in attachments or []:
            if "file_id" in attachment and attachment.get("file_id") is not None:
                file_id = str(attachment.get("file_id"))
                file_obj = self._find_file(file_id)
                if file_obj is None:
                    raise ValueError(f"File with ID '{file_id}' not found.")
                processed_attachments.append(file_id)
            elif "event_details" in attachment and attachment.get("event_details") is not None:
                processed_attachments.append(copy.deepcopy(attachment.get("event_details")))
            elif attachment.get("type") in ("file", "document", "event"):
                raise ValidationError(
                    "1 validation error for Input schema for `send_email`\nattachments\n  Invalid attachment"
                )
            else:
                processed_attachments.append(copy.deepcopy(attachment))

        email = self._send_internal_email(
            recipients=[_normalise_email(item) for item in recipients],
            subject=subject,
            body=body,
            attachments=processed_attachments,
            cc=[_normalise_email(item) for item in (cc or [])],
            bcc=[_normalise_email(item) for item in (bcc or [])],
        )
        return copy.deepcopy(email)

    def _tool_delete_email(self, args):
        email_id = self._require(args, "delete_email", "email_id", "str")
        email_id = str(email_id)
        if email_id in self._inbox["emails"]:
            email = self._inbox["emails"].pop(email_id)
            self._inbox["trash"][email_id] = copy.deepcopy(email)
            return f"Email with id {email_id} deleted successfully."
        for index, email in enumerate(self._new_emails):
            if str(email.get("id_")) == email_id:
                removed = self._new_emails.pop(index)
                self._new_trash.append(copy.deepcopy(removed))
                return f"Email with id {email_id} deleted successfully."
        raise ValueError(f"Email with ID '{email_id}' not found.")

    def _tool_get_unread_emails(self, args):
        result = []
        for email in self._all_emails():
            if not email.get("read", False):
                email["read"] = True
                result.append(copy.deepcopy(email))
        return result

    def _tool_get_sent_emails(self, args):
        return [copy.deepcopy(email) for email in self._all_emails() if email.get("status") == "sent"]

    def _tool_get_received_emails(self, args):
        return [copy.deepcopy(email) for email in self._all_emails() if email.get("status") == "received"]

    def _tool_get_draft_emails(self, args):
        return [copy.deepcopy(email) for email in self._all_emails() if email.get("status") == "draft"]

    def _tool_search_emails(self, args):
        query = self._require(args, "search_emails", "query", "str")
        sender = self._optional(args, "search_emails", "sender", "str", None)
        query_lower = query.lower()
        sender_lower = _normalise_email(sender).lower() if sender is not None else None
        results = []
        for email in self._all_emails():
            if sender_lower is not None and _normalise_email(str(email.get("sender", ""))).lower() != sender_lower:
                continue
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query_lower in subject or query_lower in body:
                results.append(copy.deepcopy(email))
        if not results:
            raise ValueError(
                f"No emails found with the given query ('{query}'). Try a different search term."
            )
        return results

    def _tool_search_contacts_by_name(self, args):
        query = self._require(args, "search_contacts_by_name", "query", "str")
        query_lower = query.lower()
        return [
            copy.deepcopy(contact)
            for contact in self._inbox.get("contact_list", [])
            if query_lower in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args):
        query = self._require(args, "search_contacts_by_email", "query", "str")
        query_lower = query.lower()
        return [
            copy.deepcopy(contact)
            for contact in self._inbox.get("contact_list", [])
            if query_lower in str(contact.get("email", "")).lower()
        ]

    def _tool_get_current_day(self, args):
        return self._calendar.get("current_day", "")

    def _tool_search_calendar_events(self, args):
        query = self._require(args, "search_calendar_events", "query", "str")
        date_value = self._optional(args, "search_calendar_events", "date", "str", None)
        day = self._parse_day(date_value) if date_value is not None else None
        query_lower = query.lower()
        results = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query_lower not in title and query_lower not in description:
                continue
            if day is not None and not self._event_occurs_on(event, day):
                continue
            results.append(copy.deepcopy(event))
        if not results:
            raise ValueError("No events found. Try with a different query.")
        results.sort(key=lambda item: (str(item.get("start_time", "")), str(item.get("id_", ""))))
        return results

    def _tool_get_day_calendar_events(self, args):
        day_value = self._require(args, "get_day_calendar_events", "day", "str")
        day = self._parse_day(day_value)
        results = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            if self._event_occurs_on(event, day):
                results.append(copy.deepcopy(event))
        results.sort(key=lambda item: (str(item.get("start_time", "")), str(item.get("id_", ""))))
        return results

    def _tool_create_calendar_event(self, args):
        title = self._require(args, "create_calendar_event", "title", "str")
        start_value = self._require(args, "create_calendar_event", "start_time", "str")
        end_value = self._require(args, "create_calendar_event", "end_time", "str")
        description = self._optional(args, "create_calendar_event", "description", "str", "", nullable=False)
        participants = self._optional(args, "create_calendar_event", "participants", "str_list", None)
        location = self._optional(args, "create_calendar_event", "location", "str", None)

        start_dt = self._parse_datetime(start_value)
        end_dt = self._parse_datetime(end_value)
        if end_dt <= start_dt:
            raise ValueError("End time must be after start time.")

        owner = self._inbox.get("account_email", "")
        participant_list = []
        seen = set()
        for item in participants or []:
            email = _normalise_email(item)
            key = email.lower()
            if key not in seen:
                seen.add(key)
                participant_list.append(email)
        if owner and owner.lower() not in seen:
            participant_list.append(owner)

        event_id = str(self._next_event_id)
        self._next_event_id += 1
        event = {
            "id_": event_id,
            "title": title,
            "description": description if description is not None else "",
            "start_time": self._iso(start_dt),
            "end_time": self._iso(end_dt),
            "location": location,
            "participants": participant_list,
            "all_day": False,
            "status": "confirmed",
        }
        self._new_events.append(event)
        self._new_event_ids.add(event_id)

        self._send_internal_email(
            recipients=list(event["participants"]),
            subject=f"Invitation: {event['title']}",
            body=event["description"],
            attachments=[copy.deepcopy(event)],
        )
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event_id = self._require(args, "cancel_calendar_event", "event_id", "str")
        event_id = str(event_id)
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        event["status"] = "canceled"
        self._send_internal_email(
            recipients=list(event.get("participants") or []),
            subject=f"Canceled: '{event.get('title', '')}'",
            body="The event has been canceled.",
            attachments=[copy.deepcopy(event)],
        )
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, args):
        event_id = self._require(args, "reschedule_calendar_event", "event_id", "str")
        new_start_value = self._require(args, "reschedule_calendar_event", "new_start_time", "str")
        new_end_value = self._optional(args, "reschedule_calendar_event", "new_end_time", "str", None)
        event_id = str(event_id)
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")

        new_start = self._parse_datetime(new_start_value)
        if new_end_value is None:
            old_start = datetime.fromisoformat(str(event.get("start_time")))
            old_end = datetime.fromisoformat(str(event.get("end_time")))
            new_end = new_start + (old_end - old_start)
        else:
            new_end = self._parse_datetime(new_end_value)
        if new_end <= new_start:
            raise ValueError("End time must be after start time.")

        event["start_time"] = self._iso(new_start)
        event["end_time"] = self._iso(new_end)
        self._send_internal_email(
            recipients=list(event.get("participants") or []),
            subject="Rescheduled: '{event.title}'",
            body=(
                "The event has been rescheduled. It will start on  "
                + new_start.strftime("%Y-%m-%d at %H:%M:%S")
                + " and end on "
                + new_end.strftime("%Y-%m-%d at %H:%M:%S")
                + "."
            ),
            attachments=[copy.deepcopy(event)],
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        event_id = self._require(args, "add_calendar_event_participants", "event_id", "str")
        participants = self._require(args, "add_calendar_event_participants", "participants", "str_list")
        event_id = str(event_id)
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        current = list(event.get("participants") or [])
        seen = {str(item).lower() for item in current}
        added = []
        for item in participants:
            email = _normalise_email(item)
            if email.lower() not in seen:
                seen.add(email.lower())
                current.append(email)
                added.append(email)
        event["participants"] = current
        if added:
            self._send_internal_email(
                recipients=added,
                subject=f"Invitation: {event.get('title', '')}",
                body=event.get("description", ""),
                attachments=[copy.deepcopy(event)],
            )
        return copy.deepcopy(event)

    def _tool_append_to_file(self, args):
        file_id = self._require(args, "append_to_file", "file_id", "str")
        content = self._require(args, "append_to_file", "content", "str")
        file_obj = self._find_file(str(file_id))
        if file_obj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        file_obj["content"] = str(file_obj.get("content", "")) + content
        file_obj["last_modified"] = self._now_iso()
        file_obj["size"] = len(file_obj["content"])
        return copy.deepcopy(file_obj)

    def _tool_search_files_by_filename(self, args):
        filename = self._require(args, "search_files_by_filename", "filename", "str")
        filename_lower = filename.lower()
        results = [
            copy.deepcopy(file_obj)
            for file_obj in self._all_files()
            if filename_lower in str(file_obj.get("filename", "")).lower()
        ]
        if not results:
            raise ValueError(f"No files found with filename '{filename}'.")
        results.sort(key=lambda item: _numeric_id_key(item.get("id_")))
        return results

    def _tool_create_file(self, args):
        filename = self._require(args, "create_file", "filename", "str")
        content = self._require(args, "create_file", "content", "str")
        file_id = str(self._next_file_id)
        self._next_file_id += 1
        file_obj = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "owner": self._cloud_drive.get("account_email", ""),
            "last_modified": self._now_iso(),
            "shared_with": {},
            "size": len(content),
        }
        self._new_files.append(file_obj)
        self._new_file_ids[file_id] = filename
        return copy.deepcopy(file_obj)

    def _tool_delete_file(self, args):
        file_id = self._require(args, "delete_file", "file_id", "str")
        file_id = str(file_id)
        if file_id in self._cloud_drive["files"]:
            return copy.deepcopy(self._cloud_drive["files"].pop(file_id))
        for index, file_obj in enumerate(self._new_files):
            if str(file_obj.get("id_")) == file_id:
                return copy.deepcopy(self._new_files.pop(index))
        raise ValueError(f"File with ID '{file_id}' not found.")

    def _tool_get_file_by_id(self, args):
        file_id = self._require(args, "get_file_by_id", "file_id", "str")
        file_obj = self._find_file(str(file_id))
        if file_obj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(file_obj)

    def _tool_list_files(self, args):
        files = [copy.deepcopy(file_obj) for file_obj in self._all_files()]
        files.sort(key=lambda item: _numeric_id_key(item.get("id_")))
        return files

    def _tool_share_file(self, args):
        file_id = self._require(args, "share_file", "file_id", "str")
        email = self._require(args, "share_file", "email", "str")
        permission = self._require(args, "share_file", "permission", "str")
        if permission not in ("r", "rw"):
            raise ValidationError(
                "1 validation error for Input schema for `share_file`\npermission\n  Input should be 'r' or 'rw'"
            )
        file_obj = self._find_file(str(file_id))
        if file_obj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        shared_with = file_obj.setdefault("shared_with", {})
        shared_with[_normalise_email(email)] = permission
        return copy.deepcopy(file_obj)

    def _tool_search_files(self, args):
        query = self._require(args, "search_files", "query", "str")
        query_lower = query.lower()
        results = [
            copy.deepcopy(file_obj)
            for file_obj in self._all_files()
            if query_lower in str(file_obj.get("content", "")).lower()
        ]
        if not results:
            raise ValueError(
                f"No files found with the given query ('{query}'). Try a different search term."
            )
        results.sort(key=lambda item: _numeric_id_key(item.get("id_")))
        return results

    # ------------------------------------------------------------------
    # Public call interface
    # ------------------------------------------------------------------
    def _dispatch(self, tool, args):
        handlers = {
            "send_email": self._tool_send_email,
            "delete_email": self._tool_delete_email,
            "get_unread_emails": self._tool_get_unread_emails,
            "get_sent_emails": self._tool_get_sent_emails,
            "get_received_emails": self._tool_get_received_emails,
            "get_draft_emails": self._tool_get_draft_emails,
            "search_emails": self._tool_search_emails,
            "search_contacts_by_name": self._tool_search_contacts_by_name,
            "search_contacts_by_email": self._tool_search_contacts_by_email,
            "get_current_day": self._tool_get_current_day,
            "search_calendar_events": self._tool_search_calendar_events,
            "get_day_calendar_events": self._tool_get_day_calendar_events,
            "create_calendar_event": self._tool_create_calendar_event,
            "cancel_calendar_event": self._tool_cancel_calendar_event,
            "reschedule_calendar_event": self._tool_reschedule_calendar_event,
            "add_calendar_event_participants": self._tool_add_calendar_event_participants,
            "append_to_file": self._tool_append_to_file,
            "search_files_by_filename": self._tool_search_files_by_filename,
            "create_file": self._tool_create_file,
            "delete_file": self._tool_delete_file,
            "get_file_by_id": self._tool_get_file_by_id,
            "list_files": self._tool_list_files,
            "share_file": self._tool_share_file,
            "search_files": self._tool_search_files,
        }
        handler = handlers.get(tool)
        if handler is None:
            raise ValueError(f"Invalid tool {tool} provided.")
        return handler(args)

    def call(self, tool: str, args: dict) -> dict:
        try:
            if not isinstance(tool, str):
                return {
                    "tool": tool,
                    "args": args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            if not isinstance(args, dict):
                return {
                    "tool": tool,
                    "args": args,
                    "ok": False,
                    "result": "",
                    "error": "ValidationError: arguments must be an object",
                }
            if tool not in self._handlers():
                return {
                    "tool": tool,
                    "args": args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            result = self._dispatch(tool, args)
            return {
                "tool": tool,
                "args": self._safe_copy(args),
                "ok": True,
                "result": self._safe_copy(result),
                "error": None,
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": self._safe_copy(args),
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

    @staticmethod
    def _safe_copy(value):
        try:
            return copy.deepcopy(value)
        except Exception:
            return value

    @staticmethod
    def _handlers():
        return {
            "send_email",
            "delete_email",
            "get_unread_emails",
            "get_sent_emails",
            "get_received_emails",
            "get_draft_emails",
            "search_emails",
            "search_contacts_by_name",
            "search_contacts_by_email",
            "get_current_day",
            "search_calendar_events",
            "get_day_calendar_events",
            "create_calendar_event",
            "cancel_calendar_event",
            "reschedule_calendar_event",
            "add_calendar_event_participants",
            "append_to_file",
            "search_files_by_filename",
            "create_file",
            "delete_file",
            "get_file_by_id",
            "list_files",
            "share_file",
            "search_files",
        }
