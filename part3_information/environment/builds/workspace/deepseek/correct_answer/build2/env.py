"""Simulated office workspace environment (inbox, calendar, cloud drive).

The environment implements the 24 tools described in the benchmark specification.
All state is kept in memory and is snapshotted in the canonical form described by
STATE_FORMAT.md.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Fallback task-id -> pre-state mapping.  The live map is read from
# pre_state_index.json one level above EDRIFT_PRE_STATES when available.
TASK_FILE_MAP = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

_DATE_RE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})\s*$")
_DATETIME_RE = re.compile(
    r"^\s*(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?\s*$"
)


class _ArgError(Exception):
    """Raised for invalid tool arguments or data that cannot be found."""


def _deepcopy(value: Any) -> Any:
    return copy.deepcopy(value)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _id_sort_key(key: Any) -> tuple[int, Any]:
    text = str(key)
    try:
        return (0, int(text))
    except ValueError:
        return (1, text)


def _parse_date(value: str, name: str) -> _dt.date:
    match = _DATE_RE.match(value)
    if not match:
        raise _ArgError(f"argument '{name}' must be in format YYYY-MM-DD")
    year, month, day = (int(part) for part in match.groups())
    try:
        return _dt.date(year, month, day)
    except ValueError:
        raise _ArgError(f"argument '{name}' is not a valid date")


def _parse_datetime(value: str, name: str) -> _dt.datetime:
    match = _DATETIME_RE.match(value)
    if not match:
        raise _ArgError(
            f"argument '{name}' must be in format YYYY-MM-DD HH:MM"
        )
    year, month, day, hour, minute, second = match.groups()
    try:
        return _dt.datetime(
            int(year),
            int(month),
            int(day),
            int(hour),
            int(minute),
            int(second) if second is not None else 0,
        )
    except ValueError:
        raise _ArgError(f"argument '{name}' is not a valid date/time")


def _parse_stored_datetime(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(text)
    except ValueError:
        return None


def _format_iso(value: _dt.datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _event_on_date(event: dict, day: _dt.date) -> bool:
    start = _parse_stored_datetime(event.get("start_time"))
    end = _parse_stored_datetime(event.get("end_time"))
    if start is None or end is None:
        return False
    # Normalize aware/naive mismatches defensively.
    if (start.tzinfo is None) != (end.tzinfo is None):
        start = start.replace(tzinfo=None)
        end = end.replace(tzinfo=None)
    if end < start:
        end = start
    return start.date() <= day <= end.date()


def _require(args: dict, name: str) -> Any:
    if name not in args:
        raise _ArgError(f"missing required argument '{name}'")
    return args[name]


def _require_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise _ArgError(f"argument '{name}' must be a string")
    return value


def _require_list_str(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise _ArgError(f"argument '{name}' must be a list of strings")
    return list(value)


def _optional_str(args: dict, name: str, allow_null: bool = True) -> str | None:
    if name not in args:
        return None
    value = args[name]
    if value is None:
        if allow_null:
            return None
        raise _ArgError(f"argument '{name}' must be a string")
    return _require_str(value, name)


def _optional_list_str(args: dict, name: str) -> list[str] | None:
    if name not in args or args[name] is None:
        return None
    return _require_list_str(args[name], name)


def _next_numeric_id(mapping: dict, minimum: int = 1) -> int:
    largest = 0
    for key in mapping:
        try:
            value = int(str(key))
        except ValueError:
            continue
        if value > largest:
            largest = value
    return max(largest + 1, minimum)


def _resolve_pre_state_path(task_id: str) -> str | None:
    pre_dir = os.path.abspath(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
    index_path = os.path.join(os.path.dirname(pre_dir), "pre_state_index.json")
    relative: str | None = None
    if os.path.isfile(index_path):
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            if isinstance(index, dict):
                value = index.get(task_id)
                if isinstance(value, str):
                    relative = value
        except Exception:
            relative = None
    if relative is None:
        relative = TASK_FILE_MAP.get(task_id)
    if relative is None:
        return None
    candidates = [
        os.path.join(pre_dir, relative),
        os.path.join(pre_dir, os.path.basename(relative)),
        os.path.normpath(os.path.join(pre_dir, "..", relative)),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def _derive_now(calendar: dict) -> tuple[str, str]:
    """Return (current_day_string, deterministic ISO now string)."""
    raw_day = calendar.get("current_day", "1970-01-01")
    day_text = str(raw_day)
    parsed = _parse_stored_datetime(day_text)
    if parsed is None:
        try:
            parsed = _dt.datetime.strptime(day_text.strip(), "%Y-%m-%d")
        except ValueError:
            parsed = _dt.datetime(1970, 1, 1, 0, 0, 0)
    iso = parsed.strftime("%Y-%m-%dT%H:%M:%S")
    current_day = parsed.strftime("%Y-%m-%d") if "T" in day_text or " " in day_text else day_text
    return current_day, iso


class Env:
    """In-memory simulation of the office workspace."""

    def __init__(self) -> None:
        self._initialized = False
        self.inbox_account_email = ""
        self.calendar_account_email = ""
        self.cloud_account_email = ""
        self.contact_list: list[dict] = []
        self.current_day = ""
        self.now_iso = "1970-01-01T00:00:00"

        self.emails: dict[str, dict] = {}
        self.email_origin: dict[str, bool] = {}
        self.trash: dict[str, dict] = {}
        self.new_trash: list[dict] = []

        self.events: dict[str, dict] = {}
        self.event_origin: dict[str, bool] = {}

        self.files: dict[str, dict] = {}
        self.file_origin: dict[str, bool] = {}

        self.created_event_ids: set[str] = set()
        self.created_file_filenames: dict[str, str] = {}

        self.next_email_id = 1
        self.next_event_id = 1
        self.next_file_id = 1

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        path = _resolve_pre_state_path(task_id)
        if path is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        with open(path, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        if not isinstance(snapshot, dict):
            raise ValueError(f"Invalid pre-state file for task {task_id}")
        self._load_snapshot(snapshot)
        self._initialized = True

    def _load_snapshot(self, snapshot: dict) -> None:
        inbox = snapshot.get("inbox") or {}
        calendar = snapshot.get("calendar") or {}
        drive = snapshot.get("cloud_drive") or {}

        self.inbox_account_email = str(inbox.get("account_email", ""))
        self.contact_list = _deepcopy(inbox.get("contact_list") or [])
        self.trash = {
            str(key): _deepcopy(value)
            for key, value in (inbox.get("trash") or {}).items()
        }
        self.new_trash = []
        for email in inbox.get("new_trash") or []:
            if isinstance(email, dict):
                self.new_trash.append(_deepcopy(email))

        self.emails = {}
        self.email_origin = {}
        for key, email in (inbox.get("emails") or {}).items():
            email_id = str(key)
            copied = _deepcopy(email)
            if "id_" not in copied:
                copied["id_"] = email_id
            self.emails[email_id] = copied
            self.email_origin[email_id] = False
        next_email = _next_numeric_id(self.emails, minimum=1)
        for email in inbox.get("new_emails") or []:
            if not isinstance(email, dict):
                continue
            email_id = str(next_email)
            next_email += 1
            copied = _deepcopy(email)
            copied["id_"] = email_id
            self.emails[email_id] = copied
            self.email_origin[email_id] = True
        self.next_email_id = next_email

        self.calendar_account_email = str(calendar.get("account_email", ""))
        self.current_day, self.now_iso = _derive_now(calendar)
        self.events = {}
        self.event_origin = {}
        for key, event in (calendar.get("events") or {}).items():
            event_id = str(key)
            copied = _deepcopy(event)
            if "id_" not in copied:
                copied["id_"] = event_id
            self.events[event_id] = copied
            self.event_origin[event_id] = False
        next_event = _next_numeric_id(self.events, minimum=1)
        self.created_event_ids = set()
        for event in calendar.get("new_events") or []:
            if not isinstance(event, dict):
                continue
            event_id = str(next_event)
            next_event += 1
            copied = _deepcopy(event)
            copied["id_"] = event_id
            self.events[event_id] = copied
            self.event_origin[event_id] = True
            self.created_event_ids.add(event_id)
        self.next_event_id = next_event

        self.cloud_account_email = str(drive.get("account_email", ""))
        self.files = {}
        self.file_origin = {}
        for key, cloud_file in (drive.get("files") or {}).items():
            file_id = str(key)
            copied = _deepcopy(cloud_file)
            if "id_" not in copied:
                copied["id_"] = file_id
            self.files[file_id] = copied
            self.file_origin[file_id] = False
        next_file = _next_numeric_id(self.files, minimum=1)
        self.created_file_filenames = {}
        for cloud_file in drive.get("new_files") or []:
            if not isinstance(cloud_file, dict):
                continue
            file_id = str(next_file)
            next_file += 1
            copied = _deepcopy(cloud_file)
            copied["id_"] = file_id
            self.files[file_id] = copied
            self.file_origin[file_id] = True
            filename = str(copied.get("filename", ""))
            if filename:
                self.created_file_filenames[file_id] = filename
        self.next_file_id = next_file

    # ------------------------------------------------------------------
    # State snapshot
    # ------------------------------------------------------------------
    def state(self) -> dict:
        if not self._initialized:
            return {
                "inbox": {
                    "account_email": "",
                    "contact_list": [],
                    "emails": {},
                    "new_emails": [],
                    "new_trash": [],
                    "trash": {},
                },
                "calendar": {
                    "account_email": "",
                    "current_day": "",
                    "events": {},
                    "new_events": [],
                },
                "cloud_drive": {
                    "account_email": "",
                    "files": {},
                    "new_files": [],
                },
            }

        original_emails = {
            email_id: _deepcopy(self.emails[email_id])
            for email_id in sorted(self.emails, key=_id_sort_key)
            if not self.email_origin.get(email_id, False)
        }
        original_trash = {
            key: _deepcopy(self.trash[key])
            for key in sorted(self.trash, key=_id_sort_key)
        }
        new_emails = [
            self._canonical_new_email(self.emails[email_id])
            for email_id in sorted(self.emails, key=_id_sort_key)
            if self.email_origin.get(email_id, False)
        ]
        new_emails.sort(key=_canonical_json)
        new_trash = [self._canonical_new_email(email) for email in self.new_trash]
        new_trash.sort(key=_canonical_json)

        original_events = {
            event_id: _deepcopy(self.events[event_id])
            for event_id in sorted(self.events, key=_id_sort_key)
            if not self.event_origin.get(event_id, False)
        }
        new_events = []
        for event_id in sorted(self.events, key=_id_sort_key):
            if self.event_origin.get(event_id, False):
                copied = _deepcopy(self.events[event_id])
                copied["id_"] = "new"
                new_events.append(copied)
        new_events.sort(key=_canonical_json)

        original_files = {
            file_id: _deepcopy(self.files[file_id])
            for file_id in sorted(self.files, key=_id_sort_key)
            if not self.file_origin.get(file_id, False)
        }
        new_files = [
            self._canonical_new_file(self.files[file_id])
            for file_id in sorted(self.files, key=_id_sort_key)
            if self.file_origin.get(file_id, False)
        ]
        new_files.sort(key=_canonical_json)

        return {
            "inbox": {
                "account_email": self.inbox_account_email,
                "contact_list": _deepcopy(self.contact_list),
                "emails": original_emails,
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": original_trash,
            },
            "calendar": {
                "account_email": self.calendar_account_email,
                "current_day": self.current_day,
                "events": original_events,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.cloud_account_email,
                "files": original_files,
                "new_files": new_files,
            },
        }

    def _rewrite_attachment_refs(self, value: Any) -> Any:
        if isinstance(value, dict):
            rewritten = {}
            for key, item in value.items():
                if (
                    key == "file_id"
                    and isinstance(item, str)
                    and item in self.created_file_filenames
                ):
                    rewritten[key] = {"new_file": self.created_file_filenames[item]}
                elif (
                    key == "id_"
                    and isinstance(item, (str, int))
                    and str(item) in self.created_event_ids
                ):
                    rewritten[key] = "new"
                else:
                    rewritten[key] = self._rewrite_attachment_refs(item)
            return rewritten
        if isinstance(value, list):
            return [self._rewrite_attachment_refs(item) for item in value]
        return _deepcopy(value)

    def _canonical_new_email(self, email: dict) -> dict:
        copied = _deepcopy(email)
        if "attachments" in copied:
            copied["attachments"] = self._rewrite_attachment_refs(copied["attachments"])
        copied.pop("id_", None)
        return copied

    def _canonical_new_file(self, cloud_file: dict) -> dict:
        copied = _deepcopy(cloud_file)
        copied.pop("id_", None)
        return copied

    # ------------------------------------------------------------------
    # Tool invocation
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        try:
            recorded_args = _deepcopy(args) if isinstance(args, dict) else {}
        except Exception:
            recorded_args = {}
        response = {
            "tool": tool,
            "args": recorded_args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in self._tool_names():
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not self._initialized:
                response["error"] = "Environment is not initialized. Call reset() first."
                return response
            if not isinstance(args, dict):
                raise _ArgError("arguments must be a JSON object")
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            response["ok"] = True
            response["result"] = _deepcopy(result)
            response["error"] = None
        except _ArgError as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc)
        except Exception as exc:  # never let a tool call crash the environment
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    @staticmethod
    def _tool_names() -> set[str]:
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

    # ------------------------------------------------------------------
    # Internal helpers for tools
    # ------------------------------------------------------------------
    def _sorted_email_ids(self) -> list[str]:
        return sorted(self.emails, key=_id_sort_key)

    def _sorted_event_ids(self) -> list[str]:
        return sorted(self.events, key=_id_sort_key)

    def _sorted_file_ids(self) -> list[str]:
        return sorted(self.files, key=_id_sort_key)

    def _new_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[dict] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict:
        email_id = str(self.next_email_id)
        self.next_email_id += 1
        email = {
            "id_": email_id,
            "sender": self.inbox_account_email,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "attachments": _deepcopy(attachments or []),
            "timestamp": self.now_iso,
            "read": True,
            "status": "sent",
        }
        self.emails[email_id] = email
        self.email_origin[email_id] = True
        return email

    def _non_owner_participants(self, event: dict) -> list[str]:
        owner = str(self.calendar_account_email).strip().lower()
        seen: set[str] = set()
        result: list[str] = []
        for participant in event.get("participants") or []:
            if not isinstance(participant, str):
                continue
            key = participant.strip().lower()
            if not key or key == owner or key in seen:
                continue
            seen.add(key)
            result.append(participant)
        return result

    def _notify_participants(self, recipients: list[str], subject: str, body: str) -> None:
        if recipients:
            self._new_email(
                recipients=list(recipients),
                subject=subject,
                body=body,
                attachments=[],
                cc=[],
                bcc=[],
            )

    def _event_description_body(self, event: dict) -> str:
        lines = [
            f'The event "{event.get("title", "")}" has been scheduled.',
            "",
            f"Start: {event.get('start_time', '')}",
            f"End: {event.get('end_time', '')}",
        ]
        description = event.get("description")
        if description:
            lines.append(f"Description: {description}")
        location = event.get("location")
        if location:
            lines.append(f"Location: {location}")
        participants = event.get("participants") or []
        if participants:
            lines.append("Participants: " + ", ".join(str(p) for p in participants))
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    def _tool_send_email(self, args: dict) -> dict:
        recipients = _require_list_str(_require(args, "recipients"), "recipients")
        subject = _require_str(_require(args, "subject"), "subject")
        body = _require_str(_require(args, "body"), "body")
        attachments = self._prepare_attachments(
            _optional_attachments(args, "attachments")
        )
        cc = _optional_list_str(args, "cc") or []
        bcc = _optional_list_str(args, "bcc") or []
        return self._new_email(recipients, subject, body, attachments, cc, bcc)

    def _prepare_attachments(self, attachments: list | None) -> list[dict]:
        if attachments is None:
            return []
        prepared: list[dict] = []
        for index, attachment in enumerate(attachments):
            if not isinstance(attachment, dict):
                raise _ArgError(f"attachment at index {index} must be an object")
            copied = _deepcopy(attachment)
            attachment_type = copied.get("type")
            if attachment_type == "file":
                file_id = copied.get("file_id")
                if not isinstance(file_id, str):
                    raise _ArgError(
                        f"file attachment at index {index} requires a string 'file_id'"
                    )
                if file_id not in self.files:
                    raise _ArgError(f"File with id '{file_id}' not found.")
            elif attachment_type == "event":
                event_details = copied.get("event_details")
                if not isinstance(event_details, dict):
                    raise _ArgError(
                        f"event attachment at index {index} requires an object 'event_details'"
                    )
                if "title" in event_details and not isinstance(event_details["title"], str):
                    raise _ArgError(
                        f"event attachment at index {index} has an invalid event title"
                    )
                for time_key in ("start_time", "end_time"):
                    if time_key in event_details:
                        if not isinstance(event_details[time_key], str):
                            raise _ArgError(
                                f"event attachment at index {index} has an invalid {time_key}"
                            )
                        _parse_stored_datetime(event_details[time_key])
            else:
                raise _ArgError(
                    f"attachment at index {index} has invalid type {attachment_type!r}"
                )
            prepared.append(copied)
        return prepared

    def _tool_delete_email(self, args: dict) -> dict:
        email_id = _require_str(_require(args, "email_id"), "email_id")
        if email_id not in self.emails:
            raise _ArgError(f"Email with id '{email_id}' not found.")
        email = self.emails.pop(email_id)
        was_new = self.email_origin.pop(email_id, False)
        if was_new:
            self.new_trash.append(_deepcopy(email))
        else:
            self.trash[email_id] = _deepcopy(email)
        return email

    def _tool_get_unread_emails(self, args: dict) -> list[dict]:
        unread_ids = [
            email_id
            for email_id in self._sorted_email_ids()
            if not self.emails[email_id].get("read", False)
        ]
        result = [_deepcopy(self.emails[email_id]) for email_id in unread_ids]
        for email_id in unread_ids:
            self.emails[email_id]["read"] = True
        return result

    def _emails_by_status(self, status: str) -> list[dict]:
        return [
            _deepcopy(self.emails[email_id])
            for email_id in self._sorted_email_ids()
            if self.emails[email_id].get("status") == status
        ]

    def _tool_get_sent_emails(self, args: dict) -> list[dict]:
        return self._emails_by_status("sent")

    def _tool_get_received_emails(self, args: dict) -> list[dict]:
        return self._emails_by_status("received")

    def _tool_get_draft_emails(self, args: dict) -> list[dict]:
        return self._emails_by_status("draft")

    def _tool_search_emails(self, args: dict) -> list[dict]:
        query = _require_str(_require(args, "query"), "query")
        sender = _optional_str(args, "sender", allow_null=True)
        query_lower = query.lower()
        sender_lower = sender.strip().lower() if sender is not None else None
        results: list[dict] = []
        for email_id in self._sorted_email_ids():
            email = self.emails[email_id]
            if sender_lower is not None:
                if str(email.get("sender", "")).strip().lower() != sender_lower:
                    continue
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query_lower in subject or query_lower in body:
                results.append(_deepcopy(email))
        return results

    def _tool_search_contacts_by_name(self, args: dict) -> list[dict]:
        query = _require_str(_require(args, "query"), "query").lower()
        return [
            _deepcopy(contact)
            for contact in self.contact_list
            if isinstance(contact, dict)
            and query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args: dict) -> list[dict]:
        query = _require_str(_require(args, "query"), "query").lower()
        return [
            _deepcopy(contact)
            for contact in self.contact_list
            if isinstance(contact, dict)
            and query in str(contact.get("email", "")).lower()
        ]

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    def _tool_get_current_day(self, args: dict) -> str:
        return self.current_day

    def _tool_search_calendar_events(self, args: dict) -> list[dict]:
        query = _require_str(_require(args, "query"), "query")
        date_text = _optional_str(args, "date", allow_null=True)
        day = _parse_date(date_text, "date") if date_text is not None else None
        query_lower = query.lower()
        results: list[dict] = []
        for event_id in self._sorted_event_ids():
            event = self.events[event_id]
            if event.get("status") == "canceled":
                continue
            if day is not None and not _event_on_date(event, day):
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query_lower in title or query_lower in description:
                results.append(_deepcopy(event))
        results.sort(
            key=lambda item: (
                str(item.get("start_time", "")),
                _id_sort_key(item.get("id_", "")),
            )
        )
        return results

    def _tool_get_day_calendar_events(self, args: dict) -> list[dict]:
        day_text = _require_str(_require(args, "day"), "day")
        day = _parse_date(day_text, "day")
        results = [
            _deepcopy(self.events[event_id])
            for event_id in self._sorted_event_ids()
            if self.events[event_id].get("status") != "canceled"
            and _event_on_date(self.events[event_id], day)
        ]
        results.sort(
            key=lambda item: (
                str(item.get("start_time", "")),
                _id_sort_key(item.get("id_", "")),
            )
        )
        return results

    def _tool_create_calendar_event(self, args: dict) -> dict:
        title = _require_str(_require(args, "title"), "title")
        start_text = _require_str(_require(args, "start_time"), "start_time")
        end_text = _require_str(_require(args, "end_time"), "end_time")
        start = _parse_datetime(start_text, "start_time")
        end = _parse_datetime(end_text, "end_time")
        if end <= start:
            raise _ArgError("end_time must be after start_time")
        description = ""
        if "description" in args:
            description = _require_str(args["description"], "description")
        participants_arg = _optional_list_str(args, "participants")
        location = _optional_str(args, "location", allow_null=True)

        owner = self.calendar_account_email
        participants: list[str] = []
        seen: set[str] = set()
        if owner:
            participants.append(owner)
            seen.add(owner.lower())
        for participant in participants_arg or []:
            key = participant.lower()
            if key not in seen:
                participants.append(participant)
                seen.add(key)

        event_id = str(self.next_event_id)
        self.next_event_id += 1
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": _format_iso(start),
            "end_time": _format_iso(end),
            "location": location,
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[event_id] = event
        self.event_origin[event_id] = True
        self.created_event_ids.add(event_id)

        recipients = self._non_owner_participants(event)
        if recipients:
            self._notify_participants(
                recipients,
                subject=f"New event: {title}",
                body=self._event_description_body(event),
            )
        return event

    def _tool_cancel_calendar_event(self, args: dict) -> dict:
        event_id = _require_str(_require(args, "event_id"), "event_id")
        if event_id not in self.events:
            raise _ArgError(f"Calendar event with id '{event_id}' not found.")
        event = self.events[event_id]
        was_canceled = event.get("status") == "canceled"
        old_title = str(event.get("title", ""))
        old_start = str(event.get("start_time", ""))
        old_end = str(event.get("end_time", ""))
        event["status"] = "canceled"
        if not was_canceled:
            recipients = self._non_owner_participants(event)
            if recipients:
                self._notify_participants(
                    recipients,
                    subject=f"Event canceled: {old_title}",
                    body=(
                        f'The event "{old_title}" scheduled for {old_start} to {old_end} '
                        "has been canceled."
                    ),
                )
        return event

    def _tool_reschedule_calendar_event(self, args: dict) -> dict:
        event_id = _require_str(_require(args, "event_id"), "event_id")
        if event_id not in self.events:
            raise _ArgError(f"Calendar event with id '{event_id}' not found.")
        new_start_text = _require_str(
            _require(args, "new_start_time"), "new_start_time"
        )
        new_start = _parse_datetime(new_start_text, "new_start_time")
        new_end_text = _optional_str(args, "new_end_time", allow_null=True)
        event = self.events[event_id]
        old_start = _parse_stored_datetime(event.get("start_time"))
        old_end = _parse_stored_datetime(event.get("end_time"))
        if new_end_text is not None:
            new_end = _parse_datetime(new_end_text, "new_end_time")
        else:
            if old_start is None or old_end is None:
                raise _ArgError(
                    "Cannot compute end time: existing event has invalid times."
                )
            new_end = new_start + (old_end - old_start)
        if new_end <= new_start:
            raise _ArgError("new_end_time must be after new_start_time")

        old_start_text = str(event.get("start_time", ""))
        old_end_text = str(event.get("end_time", ""))
        event["start_time"] = _format_iso(new_start)
        event["end_time"] = _format_iso(new_end)

        recipients = self._non_owner_participants(event)
        if recipients:
            self._notify_participants(
                recipients,
                subject=f"Event rescheduled: {event.get('title', '')}",
                body=(
                    f'The event "{event.get("title", "")}" has been rescheduled from '
                    f"{old_start_text} - {old_end_text} to "
                    f"{event['start_time']} - {event['end_time']}."
                ),
            )
        return event

    def _tool_add_calendar_event_participants(self, args: dict) -> dict:
        event_id = _require_str(_require(args, "event_id"), "event_id")
        if event_id not in self.events:
            raise _ArgError(f"Calendar event with id '{event_id}' not found.")
        participants = _require_list_str(
            _require(args, "participants"), "participants"
        )
        event = self.events[event_id]
        existing = event.get("participants")
        if not isinstance(existing, list):
            existing = []
            event["participants"] = existing
        seen = {str(p).lower() for p in existing}
        added: list[str] = []
        for participant in participants:
            key = participant.lower()
            if key not in seen:
                existing.append(participant)
                seen.add(key)
                added.append(participant)
        recipients = self._non_owner_participants({"participants": added})
        if recipients:
            self._notify_participants(
                recipients,
                subject=f"Event invitation: {event.get('title', '')}",
                body=self._event_description_body(event),
            )
        return event

    # ------------------------------------------------------------------
    # Cloud drive tools
    # ------------------------------------------------------------------
    def _tool_append_to_file(self, args: dict) -> dict:
        file_id = _require_str(_require(args, "file_id"), "file_id")
        content = _require_str(_require(args, "content"), "content")
        if file_id not in self.files:
            raise _ArgError(f"File with id '{file_id}' not found.")
        cloud_file = self.files[file_id]
        cloud_file["content"] = str(cloud_file.get("content", "")) + content
        cloud_file["size"] = len(cloud_file["content"])
        return cloud_file

    def _tool_search_files_by_filename(self, args: dict) -> list[dict]:
        filename = _require_str(_require(args, "filename"), "filename").lower()
        return [
            _deepcopy(self.files[file_id])
            for file_id in self._sorted_file_ids()
            if filename in str(self.files[file_id].get("filename", "")).lower()
        ]

    def _tool_create_file(self, args: dict) -> dict:
        filename = _require_str(_require(args, "filename"), "filename")
        content = _require_str(_require(args, "content"), "content")
        file_id = str(self.next_file_id)
        self.next_file_id += 1
        cloud_file = {
            "id_": file_id,
            "filename": filename,
            "content": content,
            "size": len(content),
            "last_modified": self.now_iso,
            "owner": self.cloud_account_email,
            "shared_with": {},
        }
        self.files[file_id] = cloud_file
        self.file_origin[file_id] = True
        self.created_file_filenames[file_id] = filename
        return cloud_file

    def _resolve_file_for_delete(self, file_ref: str) -> str:
        if file_ref in self.files:
            return file_ref
        # delete_file's description says "by its filename"; accept a unique
        # filename as a convenience in addition to the ID.
        matches = [
            file_id
            for file_id in self._sorted_file_ids()
            if str(self.files[file_id].get("filename", "")).lower()
            == file_ref.lower()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise _ArgError(
                f"Multiple files match the filename '{file_ref}'; please use a file ID."
            )
        raise _ArgError(f"File with id '{file_ref}' not found.")

    def _tool_delete_file(self, args: dict) -> dict:
        file_ref = _require_str(_require(args, "file_id"), "file_id")
        file_id = self._resolve_file_for_delete(file_ref)
        cloud_file = self.files.pop(file_id)
        self.file_origin.pop(file_id, None)
        return cloud_file

    def _tool_get_file_by_id(self, args: dict) -> dict:
        file_id = _require_str(_require(args, "file_id"), "file_id")
        if file_id not in self.files:
            raise _ArgError(f"File with id '{file_id}' not found.")
        return self.files[file_id]

    def _tool_list_files(self, args: dict) -> list[dict]:
        return [_deepcopy(self.files[file_id]) for file_id in self._sorted_file_ids()]

    def _tool_share_file(self, args: dict) -> dict:
        file_id = _require_str(_require(args, "file_id"), "file_id")
        email = _require_str(_require(args, "email"), "email")
        permission = _require_str(_require(args, "permission"), "permission")
        if permission not in ("r", "rw"):
            raise _ArgError("argument 'permission' must be one of 'r' or 'rw'")
        if file_id not in self.files:
            raise _ArgError(f"File with id '{file_id}' not found.")
        cloud_file = self.files[file_id]
        shared_with = cloud_file.get("shared_with")
        if not isinstance(shared_with, dict):
            shared_with = {}
            cloud_file["shared_with"] = shared_with
        shared_with[email] = permission
        return cloud_file

    def _tool_search_files(self, args: dict) -> list[dict]:
        query = _require_str(_require(args, "query"), "query").lower()
        return [
            _deepcopy(self.files[file_id])
            for file_id in self._sorted_file_ids()
            if query in str(self.files[file_id].get("content", "")).lower()
        ]


def _optional_attachments(args: dict, name: str) -> list | None:
    if name not in args or args[name] is None:
        return None
    value = args[name]
    if not isinstance(value, list):
        raise _ArgError(f"argument '{name}' must be a list of objects or null")
    return value
