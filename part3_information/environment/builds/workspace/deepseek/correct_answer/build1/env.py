"""Simulated office workspace environment for the EDRIFT workspace tasks.

The environment implements the 24 tools exposed by the benchmark specification.
All state is plain JSON data; ``state()`` returns the canonical snapshot described
in STATE_FORMAT.md.
"""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_STATE_FILES = {f"UT{i}": "state_000.json" for i in range(40)}


class ToolError(Exception):
    """A recoverable tool-call error returned to the caller."""


def _deep(value: Any) -> Any:
    return copy.deepcopy(value)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _json_clone(value: Any) -> Any:
    return json.loads(json.dumps(value))


def _sort_by_content(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=_canonical_json)


def _id_sort_key(value: str) -> tuple[int, int, str]:
    text = str(value)
    if text.isdigit():
        return (0, int(text), text)
    return (1, 0, text)


def _is_scalar_string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


class Env:
    """Stateful office-workspace simulator."""

    def __init__(self) -> None:
        self._reset_runtime()

    def _reset_runtime(self) -> None:
        self._calendar_account = ""
        self._current_day = "2024-05-15"
        self._events: dict[str, dict[str, Any]] = {}
        self._orig_event_ids: set[str] = set()
        self._new_event_ids: set[str] = set()
        self._next_event_num = 1

        self._drive_account = ""
        self._files: dict[str, dict[str, Any]] = {}
        self._orig_file_ids: set[str] = set()
        self._new_file_ids: set[str] = set()
        self._file_names_by_id: dict[str, str] = {}
        self._next_file_num = 0

        self._inbox_account = ""
        self._contact_list: list[dict[str, Any]] = []
        self._emails: dict[str, dict[str, Any]] = {}
        self._orig_email_ids: set[str] = set()
        self._new_email_ids: set[str] = set()
        self._trashed_ids: set[str] = set()
        self._next_email_num = 0

    # ------------------------------------------------------------------
    # Pre-state loading and canonical state export
    # ------------------------------------------------------------------

    @staticmethod
    def _candidate_state_paths(task_id: str) -> list[Path]:
        base = Path(os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES)
        candidates: list[Path] = []

        if base.is_file():
            return [base]

        index_candidates = [base.parent / "pre_state_index.json", base / "pre_state_index.json"]
        for index_path in index_candidates:
            try:
                if not index_path.is_file():
                    continue
                index = json.loads(index_path.read_text(encoding="utf-8"))
                if isinstance(index, dict) and isinstance(index.get(task_id), str):
                    relative = Path(index[task_id])
                    candidates.append(index_path.parent / relative)
                    # If the index uses a directory name that differs from the
                    # configured pre-state directory, also try just the filename.
                    candidates.append(base / relative.name)
            except Exception:
                continue

        filename = TASK_STATE_FILES.get(task_id)
        if filename:
            candidates.append(base / filename)
        candidates.append(base / f"{task_id}.json")
        candidates.append(base / f"{task_id.lower()}.json")

        unique: list[Path] = []
        seen: set[str] = set()
        for path in candidates:
            key = str(path)
            if key not in seen:
                seen.add(key)
                unique.append(path)
        return unique

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")

        state_path: Path | None = None
        for candidate in self._candidate_state_paths(task_id):
            if candidate.is_file():
                state_path = candidate
                break
        if state_path is None:
            raise FileNotFoundError(f"No pre-state found for task {task_id!r}")

        with state_path.open("r", encoding="utf-8") as handle:
            pre = json.load(handle)
        if not isinstance(pre, dict):
            raise ValueError(f"Invalid pre-state in {state_path}")

        self._reset_runtime()

        calendar = pre.get("calendar") if isinstance(pre.get("calendar"), dict) else {}
        self._calendar_account = str(calendar.get("account_email", ""))
        self._current_day = str(calendar.get("current_day", "2024-05-15"))
        events = calendar.get("events") if isinstance(calendar.get("events"), dict) else {}
        self._events = {}
        for event_id, event in events.items():
            if isinstance(event, dict):
                copied = _deep(event)
                copied.setdefault("id_", str(event_id))
                self._events[str(event_id)] = copied
        self._orig_event_ids = set(self._events)
        numeric_event_ids = [int(i) for i in self._events if str(i).isdigit()]
        self._next_event_num = (max(numeric_event_ids) + 1) if numeric_event_ids else 1

        drive = pre.get("cloud_drive") if isinstance(pre.get("cloud_drive"), dict) else {}
        self._drive_account = str(drive.get("account_email", ""))
        files = drive.get("files") if isinstance(drive.get("files"), dict) else {}
        self._files = {}
        for file_id, file_obj in files.items():
            if isinstance(file_obj, dict):
                copied = _deep(file_obj)
                copied.setdefault("id_", str(file_id))
                self._files[str(file_id)] = copied
                self._file_names_by_id[str(file_id)] = str(copied.get("filename", ""))
        self._orig_file_ids = set(self._files)
        numeric_file_ids = [int(i) for i in self._files if str(i).isdigit()]
        self._next_file_num = (max(numeric_file_ids) + 1) if numeric_file_ids else 0

        inbox = pre.get("inbox") if isinstance(pre.get("inbox"), dict) else {}
        self._inbox_account = str(inbox.get("account_email", ""))
        contacts = inbox.get("contact_list") if isinstance(inbox.get("contact_list"), list) else []
        self._contact_list = _deep(contacts)
        self._emails = {}
        self._orig_email_ids = set()
        self._new_email_ids = set()
        self._trashed_ids = set()
        emails = inbox.get("emails") if isinstance(inbox.get("emails"), dict) else {}
        for email_id, email in emails.items():
            if isinstance(email, dict):
                copied = _deep(email)
                copied.setdefault("id_", str(email_id))
                self._emails[str(email_id)] = copied
                self._orig_email_ids.add(str(email_id))
        trash = inbox.get("trash") if isinstance(inbox.get("trash"), dict) else {}
        for email_id, email in trash.items():
            if isinstance(email, dict):
                copied = _deep(email)
                copied.setdefault("id_", str(email_id))
                self._emails[str(email_id)] = copied
                self._orig_email_ids.add(str(email_id))
                self._trashed_ids.add(str(email_id))
        all_numeric_email_ids = [int(i) for i in self._emails if str(i).isdigit()]
        self._next_email_num = (max(all_numeric_email_ids) + 1) if all_numeric_email_ids else 0

    def _now_iso(self) -> str:
        day = self._current_day
        if "T" in day:
            return day
        return f"{day}T00:00:00"

    def _next_id(self, existing_ids: set[str], counter: int) -> tuple[str, int]:
        candidate = counter
        while str(candidate) in existing_ids:
            candidate += 1
        return str(candidate), candidate + 1

    def _canonical_attachment(self, attachment: Any) -> Any:
        if not isinstance(attachment, dict):
            return _deep(attachment)
        att_type = attachment.get("type")
        if att_type == "file":
            file_id = attachment.get("file_id")
            if isinstance(file_id, str) and file_id in self._new_file_ids:
                filename = self._file_names_by_id.get(file_id)
                return {"new_file": filename if filename is not None else ""}
            return _deep(attachment)
        if att_type == "event":
            copied = _deep(attachment)
            details = copied.get("event_details")
            if isinstance(details, dict):
                event_id = details.get("id_")
                if isinstance(event_id, str) and event_id in self._new_event_ids:
                    details["id_"] = "new"
            return copied
        return _deep(attachment)

    def _canonical_email(self, email: dict[str, Any], include_id: bool) -> dict[str, Any]:
        copied = _deep(email)
        if not include_id:
            copied.pop("id_", None)
        attachments = copied.get("attachments")
        if isinstance(attachments, list):
            copied["attachments"] = [self._canonical_attachment(a) for a in attachments]
        return copied

    def state(self) -> dict[str, Any]:
        events: dict[str, Any] = {}
        for event_id in sorted(self._orig_event_ids, key=_id_sort_key):
            if event_id in self._events:
                events[event_id] = _deep(self._events[event_id])

        new_events: list[dict[str, Any]] = []
        for event_id in self._new_event_ids:
            event = self._events.get(event_id)
            if event is None:
                continue
            copied = _deep(event)
            copied["id_"] = "new"
            new_events.append(copied)

        files: dict[str, Any] = {}
        for file_id in sorted(self._orig_file_ids, key=_id_sort_key):
            if file_id in self._files:
                files[file_id] = _deep(self._files[file_id])

        new_files: list[dict[str, Any]] = []
        for file_id in self._new_file_ids:
            file_obj = self._files.get(file_id)
            if file_obj is None:
                continue
            copied = _deep(file_obj)
            copied.pop("id_", None)
            new_files.append(copied)

        emails: dict[str, Any] = {}
        trash: dict[str, Any] = {}
        for email_id in sorted(self._orig_email_ids, key=_id_sort_key):
            email = self._emails.get(email_id)
            if email is None:
                continue
            if email_id in self._trashed_ids:
                trash[email_id] = self._canonical_email(email, include_id=True)
            else:
                emails[email_id] = self._canonical_email(email, include_id=True)

        new_emails: list[dict[str, Any]] = []
        new_trash: list[dict[str, Any]] = []
        for email_id in self._new_email_ids:
            email = self._emails.get(email_id)
            if email is None:
                continue
            canonical = self._canonical_email(email, include_id=False)
            if email_id in self._trashed_ids:
                new_trash.append(canonical)
            else:
                new_emails.append(canonical)

        return {
            "calendar": {
                "account_email": self._calendar_account,
                "current_day": self._current_day,
                "events": events,
                "new_events": _sort_by_content(new_events),
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": files,
                "new_files": _sort_by_content(new_files),
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": _deep(self._contact_list),
                "emails": emails,
                "new_emails": _sort_by_content(new_emails),
                "new_trash": _sort_by_content(new_trash),
                "trash": trash,
            },
        }

    # ------------------------------------------------------------------
    # Argument validation helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _require(args: dict[str, Any], key: str, tool: str) -> Any:
        if key not in args:
            raise ToolError(f"Missing required argument '{key}' for tool '{tool}'.")
        return args[key]

    @staticmethod
    def _str_arg(
        args: dict[str, Any],
        key: str,
        tool: str,
        *,
        required: bool = True,
        nullable: bool = False,
        default: Any = None,
    ) -> Any:
        if key not in args:
            if required:
                raise ToolError(f"Missing required argument '{key}' for tool '{tool}'.")
            return default
        value = args[key]
        if value is None and nullable:
            return None
        if not isinstance(value, str):
            suffix = " or null" if nullable else ""
            raise ToolError(f"Argument '{key}' for tool '{tool}' must be a string{suffix}.")
        return value

    @staticmethod
    def _str_list_arg(
        args: dict[str, Any],
        key: str,
        tool: str,
        *,
        required: bool = True,
        nullable: bool = False,
        default: Any = None,
    ) -> Any:
        if key not in args:
            if required:
                raise ToolError(f"Missing required argument '{key}' for tool '{tool}'.")
            return default
        value = args[key]
        if value is None and nullable:
            return None
        if not _is_scalar_string_list(value):
            suffix = " or null" if nullable else ""
            raise ToolError(
                f"Argument '{key}' for tool '{tool}' must be an array of strings{suffix}."
            )
        return list(value)

    @staticmethod
    def _parse_day(value: str, label: str = "date") -> datetime:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ToolError(f"{label} must be in format YYYY-MM-DD.")
        try:
            return datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise ToolError(f"Invalid {label}: {value}.") from exc

    @staticmethod
    def _parse_event_time(value: str, label: str = "time") -> datetime:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", value):
            raise ToolError(f"{label} must be in format YYYY-MM-DD HH:MM.")
        try:
            return datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ToolError(f"Invalid {label}: {value}.") from exc

    @staticmethod
    def _iso(dt: datetime) -> str:
        return dt.strftime("%Y-%m-%dT%H:%M:%S")

    @staticmethod
    def _parse_stored_dt(value: Any) -> datetime:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1]
        return datetime.fromisoformat(text)

    # ------------------------------------------------------------------
    # Internal object helpers
    # ------------------------------------------------------------------

    def _active_emails(self) -> list[dict[str, Any]]:
        ids = [i for i in self._emails if i not in self._trashed_ids]
        return [self._emails[i] for i in sorted(ids, key=_id_sort_key)]

    def _active_files(self) -> list[dict[str, Any]]:
        return [self._files[i] for i in sorted(self._files, key=_id_sort_key)]

    def _active_events(self) -> list[tuple[str, dict[str, Any]]]:
        return [(i, self._events[i]) for i in sorted(self._events, key=_id_sort_key)]

    def _find_email(self, email_id: str) -> dict[str, Any]:
        email = self._emails.get(email_id)
        if email is None or email_id in self._trashed_ids:
            raise ToolError(f"Email with id {email_id} not found.")
        return email

    def _find_file(self, file_id: str) -> dict[str, Any]:
        file_obj = self._files.get(file_id)
        if file_obj is None:
            raise ToolError(f"File with id {file_id} not found.")
        return file_obj

    def _find_event(self, event_id: str) -> dict[str, Any]:
        event = self._events.get(event_id)
        if event is None:
            raise ToolError(f"Event with id {event_id} not found.")
        return event

    def _create_sent_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[dict[str, Any]] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict[str, Any]:
        email_id, self._next_email_num = self._next_id(set(self._emails), self._next_email_num)
        email = {
            "attachments": _deep(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": email_id,
            "read": True,
            "recipients": list(recipients),
            "sender": self._inbox_account,
            "status": "sent",
            "subject": subject,
            "timestamp": self._now_iso(),
        }
        self._emails[email_id] = email
        self._new_email_ids.add(email_id)
        return email

    def _owned_participants(self, participants: list[str] | None) -> list[str]:
        ordered: list[str] = []
        seen: set[str] = set()
        owner = self._calendar_account
        if owner:
            ordered.append(owner)
            seen.add(owner.lower())
        for participant in participants or []:
            key = participant.lower()
            if key not in seen:
                ordered.append(participant)
                seen.add(key)
        return ordered

    def _other_participants(self, participants: list[str]) -> list[str]:
        owner = self._calendar_account.lower()
        return [p for p in participants if p.lower() != owner]

    def _send_event_notification(
        self,
        recipients: list[str],
        subject: str,
        body: str,
    ) -> None:
        if not recipients:
            return
        self._create_sent_email(recipients=recipients, subject=subject, body=body)

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------

    def _tool_send_email(self, args: dict[str, Any]) -> Any:
        recipients = self._str_list_arg(args, "recipients", "send_email", required=True)
        subject = self._str_arg(args, "subject", "send_email", required=True)
        body = self._str_arg(args, "body", "send_email", required=True)
        cc = self._str_list_arg(args, "cc", "send_email", required=False, nullable=True, default=[])
        bcc = self._str_list_arg(args, "bcc", "send_email", required=False, nullable=True, default=[])

        attachments = args.get("attachments", None)
        if attachments is None:
            attachments = []
        if not isinstance(attachments, list):
            raise ToolError("Argument 'attachments' for tool 'send_email' must be an array or null.")
        normalized_attachments: list[dict[str, Any]] = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise ToolError("Each attachment must be an object.")
            att_type = attachment.get("type")
            if att_type == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise ToolError("A file attachment must have a string 'file_id'.")
                if file_id not in self._files:
                    raise ToolError(f"File with id {file_id} not found.")
            elif att_type == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError("An event attachment must have an 'event_details' object.")
                if "title" in details and not isinstance(details["title"], str):
                    raise ToolError("Event attachment 'title' must be a string.")
                if "description" in details and not isinstance(details["description"], str):
                    raise ToolError("Event attachment 'description' must be a string.")
                if "start_time" in details and not isinstance(details["start_time"], str):
                    raise ToolError("Event attachment 'start_time' must be a string.")
                if "end_time" in details and not isinstance(details["end_time"], str):
                    raise ToolError("Event attachment 'end_time' must be a string.")
                if "location" in details and details["location"] is not None and not isinstance(details["location"], str):
                    raise ToolError("Event attachment 'location' must be a string or null.")
                if "participants" in details and not _is_scalar_string_list(details["participants"]):
                    raise ToolError("Event attachment 'participants' must be an array of strings.")
            else:
                raise ToolError("Attachment 'type' must be 'file' or 'event'.")
            try:
                normalized_attachments.append(_json_clone(attachment))
            except (TypeError, ValueError) as exc:
                raise ToolError("Attachments must be JSON-serializable objects.") from exc

        email = self._create_sent_email(
            recipients=recipients,
            subject=subject,
            body=body,
            attachments=normalized_attachments,
            cc=cc,
            bcc=bcc,
        )
        return _deep(email)

    def _tool_delete_email(self, args: dict[str, Any]) -> Any:
        email_id = self._str_arg(args, "email_id", "delete_email", required=True)
        email = self._find_email(email_id)
        self._trashed_ids.add(email_id)
        return _deep(email)

    def _tool_get_unread_emails(self, args: dict[str, Any]) -> Any:
        unread = [email for email in self._active_emails() if not bool(email.get("read"))]
        result = [_deep(email) for email in unread]
        for email in unread:
            email["read"] = True
        return result

    def _tool_get_sent_emails(self, args: dict[str, Any]) -> Any:
        return [
            _deep(email)
            for email in self._active_emails()
            if str(email.get("status", "")).lower() == "sent"
        ]

    def _tool_get_received_emails(self, args: dict[str, Any]) -> Any:
        return [
            _deep(email)
            for email in self._active_emails()
            if str(email.get("status", "")).lower() == "received"
        ]

    def _tool_get_draft_emails(self, args: dict[str, Any]) -> Any:
        return [
            _deep(email)
            for email in self._active_emails()
            if str(email.get("status", "")).lower() == "draft"
        ]

    def _tool_search_emails(self, args: dict[str, Any]) -> Any:
        query = self._str_arg(args, "query", "search_emails", required=True)
        sender = self._str_arg(
            args, "sender", "search_emails", required=False, nullable=True, default=None
        )
        query_l = query.lower()
        sender_l = sender.lower() if sender is not None else None
        matches: list[dict[str, Any]] = []
        for email in self._active_emails():
            subject = str(email.get("subject", ""))
            body = str(email.get("body", ""))
            if query_l not in subject.lower() and query_l not in body.lower():
                continue
            if sender_l is not None and str(email.get("sender", "")).lower() != sender_l:
                continue
            matches.append(_deep(email))
        return matches

    def _tool_search_contacts_by_name(self, args: dict[str, Any]) -> Any:
        query = self._str_arg(args, "query", "search_contacts_by_name", required=True).lower()
        return [
            _deep(contact)
            for contact in self._contact_list
            if query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args: dict[str, Any]) -> Any:
        query = self._str_arg(args, "query", "search_contacts_by_email", required=True).lower()
        return [
            _deep(contact)
            for contact in self._contact_list
            if query in str(contact.get("email", "")).lower()
        ]

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------

    def _tool_get_current_day(self, args: dict[str, Any]) -> Any:
        return self._current_day

    @staticmethod
    def _day_of(value: Any) -> Any:
        try:
            return datetime.fromisoformat(str(value).strip().replace("Z", "+00:00")).date()
        except Exception:
            return None

    def _event_overlaps_day(self, event: dict[str, Any], day: Any) -> bool:
        start = self._day_of(event.get("start_time"))
        end = self._day_of(event.get("end_time")) or start
        if start is None:
            return False
        return start <= day <= end

    def _tool_search_calendar_events(self, args: dict[str, Any]) -> Any:
        query = self._str_arg(args, "query", "search_calendar_events", required=True)
        date_value = self._str_arg(
            args, "date", "search_calendar_events", required=False, nullable=True, default=None
        )
        target_day = None
        if date_value is not None:
            target_day = self._parse_day(date_value).date()
        query_l = query.lower()
        matches: list[dict[str, Any]] = []
        for _, event in self._active_events():
            if str(event.get("status", "")).lower() == "canceled":
                continue
            title = str(event.get("title", ""))
            description = str(event.get("description", ""))
            if query_l not in title.lower() and query_l not in description.lower():
                continue
            if target_day is not None and not self._event_overlaps_day(event, target_day):
                continue
            matches.append(event)
        matches.sort(
            key=lambda e: (
                str(e.get("start_time", "")),
                _id_sort_key(str(e.get("id_", ""))),
            )
        )
        return [_deep(event) for event in matches]

    def _tool_get_day_calendar_events(self, args: dict[str, Any]) -> Any:
        day_text = self._str_arg(args, "day", "get_day_calendar_events", required=True)
        day = self._parse_day(day_text).date()
        matches: list[dict[str, Any]] = []
        for _, event in self._active_events():
            if str(event.get("status", "")).lower() == "canceled":
                continue
            if self._event_overlaps_day(event, day):
                matches.append(event)
        matches.sort(
            key=lambda e: (
                str(e.get("start_time", "")),
                _id_sort_key(str(e.get("id_", ""))),
            )
        )
        return [_deep(event) for event in matches]

    def _tool_create_calendar_event(self, args: dict[str, Any]) -> Any:
        title = self._str_arg(args, "title", "create_calendar_event", required=True)
        start_text = self._str_arg(args, "start_time", "create_calendar_event", required=True)
        end_text = self._str_arg(args, "end_time", "create_calendar_event", required=True)
        description = self._str_arg(
            args, "description", "create_calendar_event", required=False, default=""
        )
        participants = self._str_list_arg(
            args, "participants", "create_calendar_event", required=False, nullable=True, default=None
        )
        location = self._str_arg(
            args, "location", "create_calendar_event", required=False, nullable=True, default=None
        )

        start_dt = self._parse_event_time(start_text, "start_time")
        end_dt = self._parse_event_time(end_text, "end_time")
        if end_dt < start_dt:
            raise ToolError("end_time must not be before start_time.")

        event_id, self._next_event_num = self._next_id(set(self._events), self._next_event_num)
        event = {
            "all_day": False,
            "description": description,
            "end_time": self._iso(end_dt),
            "id_": event_id,
            "location": location,
            "participants": self._owned_participants(participants),
            "start_time": self._iso(start_dt),
            "status": "confirmed",
            "title": title,
        }
        self._events[event_id] = event
        self._new_event_ids.add(event_id)

        recipients = self._other_participants(event["participants"])
        if recipients:
            location_text = location if location is not None else "No location specified"
            body = (
                f"You are invited to: {title}\n\n"
                f"Start: {event['start_time']}\n"
                f"End: {event['end_time']}\n"
                f"Location: {location_text}\n"
                f"Description: {description}"
            )
            self._send_event_notification(recipients, f"Invitation: {title}", body)
        return _deep(event)

    def _tool_cancel_calendar_event(self, args: dict[str, Any]) -> Any:
        event_id = self._str_arg(args, "event_id", "cancel_calendar_event", required=True)
        event = self._find_event(event_id)
        event["status"] = "canceled"
        recipients = self._other_participants(event.get("participants", []))
        if recipients:
            body = (
                f"The event '{event.get('title', '')}' scheduled for "
                f"{event.get('start_time', '')} - {event.get('end_time', '')} "
                f"at {event.get('location') or 'No location specified'} has been canceled.\n"
                f"Description: {event.get('description', '')}"
            )
            self._send_event_notification(
                recipients, f"Canceled: {event.get('title', '')}", body
            )
        return _deep(event)

    def _tool_reschedule_calendar_event(self, args: dict[str, Any]) -> Any:
        event_id = self._str_arg(args, "event_id", "reschedule_calendar_event", required=True)
        new_start_text = self._str_arg(
            args, "new_start_time", "reschedule_calendar_event", required=True
        )
        new_end_text = self._str_arg(
            args,
            "new_end_time",
            "reschedule_calendar_event",
            required=False,
            nullable=True,
            default=None,
        )
        event = self._find_event(event_id)
        new_start = self._parse_event_time(new_start_text, "new_start_time")
        if new_end_text is None:
            try:
                old_start = self._parse_stored_dt(event.get("start_time"))
                old_end = self._parse_stored_dt(event.get("end_time"))
                duration = old_end - old_start
            except Exception as exc:
                raise ToolError("Existing event has invalid start/end times.") from exc
            new_end = new_start + duration
        else:
            new_end = self._parse_event_time(new_end_text, "new_end_time")
        if new_end < new_start:
            raise ToolError("new_end_time must not be before new_start_time.")

        event["start_time"] = self._iso(new_start)
        event["end_time"] = self._iso(new_end)
        recipients = self._other_participants(event.get("participants", []))
        if recipients:
            body = (
                f"The event '{event.get('title', '')}' has been rescheduled to "
                f"{event['start_time']} - {event['end_time']} "
                f"at {event.get('location') or 'No location specified'}.\n"
                f"Description: {event.get('description', '')}"
            )
            self._send_event_notification(
                recipients, f"Rescheduled: {event.get('title', '')}", body
            )
        return _deep(event)

    def _tool_add_calendar_event_participants(self, args: dict[str, Any]) -> Any:
        event_id = self._str_arg(
            args, "event_id", "add_calendar_event_participants", required=True
        )
        participants = self._str_list_arg(
            args, "participants", "add_calendar_event_participants", required=True
        )
        event = self._find_event(event_id)
        existing = list(event.get("participants", []))
        seen = {p.lower() for p in existing}
        added: list[str] = []
        for participant in participants:
            key = participant.lower()
            if key not in seen:
                existing.append(participant)
                seen.add(key)
                added.append(participant)
        event["participants"] = existing
        added_recipients = self._other_participants(added)
        if added_recipients:
            body = (
                f"You have been added to the event '{event.get('title', '')}' "
                f"from {event.get('start_time', '')} to {event.get('end_time', '')} "
                f"at {event.get('location') or 'No location specified'}.\n"
                f"Description: {event.get('description', '')}"
            )
            self._send_event_notification(
                added_recipients, f"Invitation: {event.get('title', '')}", body
            )
        return _deep(event)

    # ------------------------------------------------------------------
    # Cloud drive tools
    # ------------------------------------------------------------------

    def _tool_append_to_file(self, args: dict[str, Any]) -> Any:
        file_id = self._str_arg(args, "file_id", "append_to_file", required=True)
        content = self._str_arg(args, "content", "append_to_file", required=True)
        file_obj = self._find_file(file_id)
        updated = str(file_obj.get("content", "")) + content
        file_obj["content"] = updated
        file_obj["size"] = len(updated)
        file_obj["last_modified"] = self._now_iso()
        return _deep(file_obj)

    def _tool_search_files_by_filename(self, args: dict[str, Any]) -> Any:
        filename = self._str_arg(
            args, "filename", "search_files_by_filename", required=True
        ).lower()
        return [
            _deep(file_obj)
            for file_obj in self._active_files()
            if filename in str(file_obj.get("filename", "")).lower()
        ]

    def _tool_create_file(self, args: dict[str, Any]) -> Any:
        filename = self._str_arg(args, "filename", "create_file", required=True)
        content = self._str_arg(args, "content", "create_file", required=True)
        file_id, self._next_file_num = self._next_id(set(self._files), self._next_file_num)
        file_obj = {
            "content": content,
            "filename": filename,
            "id_": file_id,
            "last_modified": self._now_iso(),
            "owner": self._drive_account,
            "shared_with": {},
            "size": len(content),
        }
        self._files[file_id] = file_obj
        self._new_file_ids.add(file_id)
        self._file_names_by_id[file_id] = filename
        return _deep(file_obj)

    def _tool_delete_file(self, args: dict[str, Any]) -> Any:
        file_id = self._str_arg(args, "file_id", "delete_file", required=True)
        resolved_id = file_id
        if resolved_id not in self._files:
            matches = [
                candidate_id
                for candidate_id, candidate in self._files.items()
                if str(candidate.get("filename", "")).lower() == file_id.lower()
            ]
            if len(matches) == 1:
                resolved_id = matches[0]
        file_obj = self._find_file(resolved_id)
        del self._files[resolved_id]
        return _deep(file_obj)

    def _tool_get_file_by_id(self, args: dict[str, Any]) -> Any:
        file_id = self._str_arg(args, "file_id", "get_file_by_id", required=True)
        return _deep(self._find_file(file_id))

    def _tool_list_files(self, args: dict[str, Any]) -> Any:
        return [_deep(file_obj) for file_obj in self._active_files()]

    def _tool_share_file(self, args: dict[str, Any]) -> Any:
        file_id = self._str_arg(args, "file_id", "share_file", required=True)
        email = self._str_arg(args, "email", "share_file", required=True)
        permission = self._str_arg(args, "permission", "share_file", required=True)
        if permission not in ("r", "rw"):
            raise ToolError("Argument 'permission' must be 'r' or 'rw'.")
        file_obj = self._find_file(file_id)
        shared_with = file_obj.get("shared_with")
        if not isinstance(shared_with, dict):
            shared_with = {}
            file_obj["shared_with"] = shared_with
        existing_key = next(
            (key for key in shared_with if str(key).lower() == email.lower()), None
        )
        shared_with[existing_key if existing_key is not None else email] = permission
        return _deep(file_obj)

    def _tool_search_files(self, args: dict[str, Any]) -> Any:
        query = self._str_arg(args, "query", "search_files", required=True).lower()
        return [
            _deep(file_obj)
            for file_obj in self._active_files()
            if query in str(file_obj.get("content", "")).lower()
        ]

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def _dispatch_table(self) -> dict[str, Any]:
        return {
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

    @staticmethod
    def _safe_args(args: Any) -> Any:
        if isinstance(args, dict):
            try:
                json.dumps(args)
                return _deep(args)
            except Exception:
                return {str(k): str(v) for k, v in args.items()}
        try:
            json.dumps(args)
            return args
        except Exception:
            return str(args)

    def call(self, tool: str, args: dict) -> dict:
        safe_args = self._safe_args(args)
        safe_tool = tool if isinstance(tool, str) else str(tool)
        try:
            tools = self._dispatch_table()
            if not isinstance(tool, str) or tool not in tools:
                return {
                    "tool": safe_tool,
                    "args": safe_args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            if not isinstance(args, dict):
                return {
                    "tool": safe_tool,
                    "args": safe_args,
                    "ok": False,
                    "result": "",
                    "error": "Arguments must be a JSON object.",
                }
            result = tools[tool](args)
            return {
                "tool": safe_tool,
                "args": safe_args,
                "ok": True,
                "result": _deep(result),
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": safe_tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:  # never crash on malformed tool calls
            return {
                "tool": safe_tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": f"Tool execution failed: {exc}",
            }
