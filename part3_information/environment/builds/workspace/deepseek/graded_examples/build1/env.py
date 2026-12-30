"""Deterministic simulator for the office workspace environment."""
from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)
DEFAULT_CURRENT_DAY = "2024-05-15"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ToolError(Exception):
    """A tool-level error that should be reported with ok=False."""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _normalize_email(value: str) -> str:
    value = value.strip()
    if "@" in value:
        local, domain = value.rsplit("@", 1)
        return local + "@" + domain.lower()
    return value


def _validate_email(value: str) -> str:
    normalized = _normalize_email(value)
    if not _EMAIL_RE.match(normalized):
        raise ToolError(f"ValidationError: Invalid email address: {value!r}")
    return normalized


def _parse_event_time(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        raise ToolError(
            f"ValueError: time data {value!r} does not match format '%Y-%m-%d %H:%M'"
        )


def _parse_day(value: str):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ToolError(
            f"ValueError: time data {value!r} does not match format '%Y-%m-%d'"
        )


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_iso_dt(value: str) -> datetime:
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass
    raise ValueError(f"Invalid datetime {value!r}")


def _numeric_id(value: Any) -> int | None:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def _max_numeric_id(values) -> int:
    result = -1
    for value in values:
        num = _numeric_id(value)
        if num is not None and num > result:
            result = num
    return result


def _valerr(tool: str, field: str, message: str) -> str:
    return (
        f"ValidationError: 1 validation error for Input schema for `{tool}`\n"
        f"{field}\n  {message}"
    )


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_obj_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


# Argument specs derived from tools.json.  Optional entries may still be absent.
_SPECS: dict[str, dict[str, Any]] = {
    "send_email": {
        "required": ["recipients", "subject", "body"],
        "props": {
            "recipients": "str_list",
            "subject": "str",
            "body": "str",
            "attachments": "obj_list_or_null",
            "cc": "str_list_or_null",
            "bcc": "str_list_or_null",
        },
    },
    "delete_email": {"required": ["email_id"], "props": {"email_id": "str"}},
    "get_unread_emails": {"required": [], "props": {}},
    "get_sent_emails": {"required": [], "props": {}},
    "get_received_emails": {"required": [], "props": {}},
    "get_draft_emails": {"required": [], "props": {}},
    "search_emails": {
        "required": ["query"],
        "props": {"query": "str", "sender": "str_or_null"},
    },
    "search_contacts_by_name": {"required": ["query"], "props": {"query": "str"}},
    "search_contacts_by_email": {"required": ["query"], "props": {"query": "str"}},
    "get_current_day": {"required": [], "props": {}},
    "search_calendar_events": {
        "required": ["query"],
        "props": {"query": "str", "date": "str_or_null"},
    },
    "get_day_calendar_events": {"required": ["day"], "props": {"day": "str"}},
    "create_calendar_event": {
        "required": ["title", "start_time", "end_time"],
        "props": {
            "title": "str",
            "start_time": "str",
            "end_time": "str",
            "description": "str",
            "participants": "str_list_or_null",
            "location": "str_or_null",
        },
    },
    "cancel_calendar_event": {"required": ["event_id"], "props": {"event_id": "str"}},
    "reschedule_calendar_event": {
        "required": ["event_id", "new_start_time"],
        "props": {
            "event_id": "str",
            "new_start_time": "str",
            "new_end_time": "str_or_null",
        },
    },
    "add_calendar_event_participants": {
        "required": ["event_id", "participants"],
        "props": {"event_id": "str", "participants": "str_list"},
    },
    "append_to_file": {
        "required": ["file_id", "content"],
        "props": {"file_id": "str", "content": "str"},
    },
    "search_files_by_filename": {
        "required": ["filename"],
        "props": {"filename": "str"},
    },
    "create_file": {
        "required": ["filename", "content"],
        "props": {"filename": "str", "content": "str"},
    },
    "delete_file": {"required": ["file_id"], "props": {"file_id": "str"}},
    "get_file_by_id": {"required": ["file_id"], "props": {"file_id": "str"}},
    "list_files": {"required": [], "props": {}},
    "share_file": {
        "required": ["file_id", "email", "permission"],
        "props": {"file_id": "str", "email": "str", "permission": "permission"},
    },
    "search_files": {"required": ["query"], "props": {"query": "str"}},
}

TOOL_NAMES = frozenset(_SPECS)


def _check_value(tool: str, field: str, value: Any, kind: str) -> None:
    if kind == "str":
        if not isinstance(value, str):
            raise ToolError(
                _valerr(
                    tool,
                    field,
                    f"Input should be a valid string [type=string_type, input_value={value!r}, "
                    f"input_type={type(value).__name__}]",
                )
            )
    elif kind == "str_or_null":
        if value is not None and not isinstance(value, str):
            raise ToolError(_valerr(tool, field, "Input should be a valid string or null"))
    elif kind == "str_list":
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise ToolError(_valerr(tool, field, "Input should be a valid list of strings"))
    elif kind == "str_list_or_null":
        if value is not None and not _is_str_list(value):
            raise ToolError(_valerr(tool, field, "Input should be a valid list of strings or null"))
    elif kind == "obj_list_or_null":
        if value is not None and not _is_obj_list(value):
            raise ToolError(_valerr(tool, field, "Input should be a valid list of objects or null"))
    elif kind == "permission":
        if value not in ("r", "rw"):
            raise ToolError(
                _valerr(
                    tool,
                    field,
                    f"Input should be 'r' or 'rw' [type=enum, input_value={value!r}, "
                    f"input_type={type(value).__name__}]",
                )
            )
    else:
        raise ToolError(_valerr(tool, field, "Unsupported schema"))


def _validate_args(tool: str, args: Any) -> None:
    if not isinstance(args, dict):
        raise ToolError(_valerr(tool, "__root__", "Input should be a valid dictionary"))
    spec = _SPECS[tool]
    for field in spec["required"]:
        if field not in args:
            raise ToolError(_valerr(tool, field, "Field required [type=missing]"))
    for field, value in args.items():
        kind = spec["props"].get(field)
        if kind is None:
            continue  # behave like a Pydantic model with extra='ignore'
        _check_value(tool, field, value, kind)


class Env:
    """Simulated email, calendar and cloud-drive workspace."""

    def __init__(self) -> None:
        self._loaded = False
        self._task_id: str | None = None
        self._pre_state: dict[str, Any] | None = None

        self._inbox_account = ""
        self._calendar_account = ""
        self._drive_account = ""
        self._current_day = DEFAULT_CURRENT_DAY
        self._contacts: list[dict[str, Any]] = []

        self._initial_emails: dict[str, dict[str, Any]] = {}
        self._new_emails: dict[str, dict[str, Any]] = {}
        self._trash: dict[str, dict[str, Any]] = {}
        self._new_trash: dict[str, dict[str, Any]] = {}
        self._email_next = 0

        self._events_initial: dict[str, dict[str, Any]] = {}
        self._events_new: dict[str, dict[str, Any]] = {}
        self._event_next = 0
        self._created_event_ids: set[str] = set()

        self._files_initial: dict[str, dict[str, Any]] = {}
        self._files_new: dict[str, dict[str, Any]] = {}
        self._file_next = 0
        self._created_files_ever: dict[str, str] = {}

    # ------------------------------------------------------------------ loading
    def reset(self, task_id: str) -> None:
        task_id = str(task_id)
        pre = self._load_pre_state(task_id)
        self._task_id = task_id
        self._pre_state = copy.deepcopy(pre)

        calendar = pre.get("calendar") if isinstance(pre, dict) else {}
        drive = pre.get("cloud_drive") if isinstance(pre, dict) else {}
        inbox = pre.get("inbox") if isinstance(pre, dict) else {}
        calendar = calendar if isinstance(calendar, dict) else {}
        drive = drive if isinstance(drive, dict) else {}
        inbox = inbox if isinstance(inbox, dict) else {}

        self._inbox_account = str(inbox.get("account_email", ""))
        self._calendar_account = str(calendar.get("account_email", self._inbox_account))
        self._drive_account = str(drive.get("account_email", self._inbox_account))
        self._current_day = str(calendar.get("current_day", DEFAULT_CURRENT_DAY))
        self._contacts = copy.deepcopy(inbox.get("contact_list", []) or [])

        self._initial_emails = copy.deepcopy(inbox.get("emails", {}) or {})
        self._trash = copy.deepcopy(inbox.get("trash", {}) or {})
        self._new_emails = {}
        self._new_trash = {}
        # Preserve any new items present in a supplied pre-state.
        pre_new_emails = copy.deepcopy(inbox.get("new_emails", []) or [])
        pre_new_trash = copy.deepcopy(inbox.get("new_trash", []) or [])
        self._email_next = _max_numeric_id(
            list(self._initial_emails.keys()) + list(self._trash.keys())
        ) + 1
        for item in pre_new_emails:
            eid = str(self._email_next)
            self._email_next += 1
            item = dict(item)
            item["id_"] = eid
            self._new_emails[eid] = item
        for item in pre_new_trash:
            eid = str(self._email_next)
            self._email_next += 1
            item = dict(item)
            item["id_"] = eid
            self._new_trash[eid] = item
        for key, email in list(self._initial_emails.items()):
            if isinstance(email, dict) and "id_" not in email:
                email["id_"] = str(key)

        self._events_initial = copy.deepcopy(calendar.get("events", {}) or {})
        self._events_new = {}
        pre_new_events = copy.deepcopy(calendar.get("new_events", []) or [])
        self._event_next = _max_numeric_id(self._events_initial.keys()) + 1
        self._created_event_ids = set()
        for item in pre_new_events:
            eid = str(self._event_next)
            self._event_next += 1
            item = dict(item)
            item["id_"] = eid
            self._events_new[eid] = item
            self._created_event_ids.add(eid)
        for key, event in list(self._events_initial.items()):
            if isinstance(event, dict) and "id_" not in event:
                event["id_"] = str(key)

        self._files_initial = copy.deepcopy(drive.get("files", {}) or {})
        self._files_new = {}
        pre_new_files = copy.deepcopy(drive.get("new_files", []) or [])
        self._file_next = _max_numeric_id(self._files_initial.keys()) + 1
        self._created_files_ever = {}
        for item in pre_new_files:
            fid = str(self._file_next)
            self._file_next += 1
            item = dict(item)
            item["id_"] = fid
            self._files_new[fid] = item
            self._created_files_ever[fid] = str(item.get("filename", ""))
        for key, file_obj in list(self._files_initial.items()):
            if isinstance(file_obj, dict) and "id_" not in file_obj:
                file_obj["id_"] = str(key)

        self._loaded = True

    def _load_pre_state(self, task_id: str) -> dict[str, Any]:
        base_value = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)
        if not base_value:
            base_value = DEFAULT_PRE_STATES_DIR
        base = Path(base_value)
        if base.is_file():
            with base.open("r", encoding="utf-8") as handle:
                return json.load(handle)

        index_path = base.parent / "pre_state_index.json"
        if not index_path.exists():
            index_path = base / "pre_state_index.json"
        index: dict[str, str] | None = None
        if index_path.exists():
            try:
                with index_path.open("r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    index = loaded
            except Exception:
                index = None

        candidates: list[Path] = []
        entry = index.get(task_id) if index else None
        if entry:
            entry_path = Path(str(entry))
            candidates.append(index_path.parent / entry_path)
            candidates.append(base / entry_path)
            candidates.append(base / entry_path.name)
        # Fallback for unknown ids or missing index.
        if index is None or task_id not in index:
            if isinstance(task_id, str) and task_id.startswith("UT") and task_id[2:].isdigit():
                candidates.append(base / f"state_{int(task_id[2:]):03d}.json")
            candidates.append(base / "state_000.json")
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                with candidate.open("r", encoding="utf-8") as handle:
                    return json.load(handle)
        raise FileNotFoundError(f"No pre-state found for task {task_id!r} in {base}")

    def _require_loaded(self) -> None:
        if not self._loaded:
            raise ToolError("ValueError: Environment has not been reset.")

    # ------------------------------------------------------------------ helpers
    @property
    def _frozen_now(self) -> str:
        return f"{self._current_day}T00:00:00"

    def _all_emails(self) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        merged.update(self._initial_emails)
        merged.update(self._new_emails)
        return merged

    def _all_events(self) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        merged.update(self._events_initial)
        merged.update(self._events_new)
        return merged

    def _all_files(self) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        merged.update(self._files_initial)
        merged.update(self._files_new)
        return merged

    def _find_event(self, event_id: str) -> dict[str, Any]:
        eid = str(event_id)
        if eid in self._events_new:
            return self._events_new[eid]
        if eid in self._events_initial:
            return self._events_initial[eid]
        raise ToolError(f"ValueError: Event with ID {event_id!r} not found.")

    def _find_file(self, file_id: str) -> tuple[dict[str, Any], bool]:
        fid = str(file_id)
        if fid in self._files_new:
            return self._files_new[fid], True
        if fid in self._files_initial:
            return self._files_initial[fid], False
        raise ToolError(f"ValueError: File with ID {file_id!r} not found.")

    def _new_id(self, kind: str) -> str:
        if kind == "email":
            value = str(self._email_next)
            self._email_next += 1
            return value
        if kind == "event":
            value = str(self._event_next)
            self._event_next += 1
            return value
        if kind == "file":
            value = str(self._file_next)
            self._file_next += 1
            return value
        raise ToolError("ValueError: Unknown id kind")

    def _add_new_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[Any] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict[str, Any]:
        eid = self._new_id("email")
        email = {
            "id_": eid,
            "sender": self._inbox_account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._frozen_now,
            "attachments": copy.deepcopy(attachments or []),
        }
        self._new_emails[eid] = email
        return copy.deepcopy(email)

    def _send_calendar_notification(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        event: dict[str, Any],
    ) -> dict[str, Any]:
        return self._add_new_email(
            recipients=list(recipients),
            subject=subject,
            body=body,
            attachments=[copy.deepcopy(event)],
        )

    def _event_matches_day(self, event: dict[str, Any], day) -> bool:
        start = event.get("start_time", "")
        return str(start)[:10] == day.isoformat()

    def _event_sort_key(self, event: dict[str, Any]):
        num = _numeric_id(event.get("id_"))
        return (str(event.get("start_time", "")), num if num is not None else 10**9, str(event.get("id_", "")))

    def _email_sort_key(self, email: dict[str, Any]):
        num = _numeric_id(email.get("id_"))
        return (num if num is not None else 10**9, str(email.get("id_", "")))

    def _file_sort_key(self, file_obj: dict[str, Any]):
        num = _numeric_id(file_obj.get("id_"))
        return (num if num is not None else 10**9, str(file_obj.get("id_", "")))

    # ------------------------------------------------------------------ tool implementation
    def call(self, tool: str, args: dict) -> dict:
        tool_name = tool if isinstance(tool, str) else str(tool)
        raw_args = args
        try:
            safe_args = copy.deepcopy(raw_args) if isinstance(raw_args, dict) else raw_args
        except Exception:
            safe_args = raw_args
        if not isinstance(tool_name, str) or tool_name not in _SPECS:
            return {
                "tool": tool_name,
                "args": safe_args if isinstance(safe_args, dict) else {},
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool_name} provided.",
            }
        if not isinstance(raw_args, dict):
            return {
                "tool": tool_name,
                "args": {},
                "ok": False,
                "result": "",
                "error": _valerr(tool_name, "__root__", "Input should be a valid dictionary"),
            }
        try:
            if not self._loaded:
                self.reset("UT0")
            _validate_args(tool_name, raw_args)
            handler = getattr(self, f"_tool_{tool_name}")
            result = handler(raw_args)
            return {
                "tool": tool_name,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool_name,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:  # pragma: no cover - defensive: never crash
            return {
                "tool": tool_name,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

    # ------------------------------------------------------------------ inbox tools
    def _tool_send_email(self, args: dict[str, Any]) -> Any:
        recipients = [_validate_email(x) for x in args["recipients"]]
        cc = [_validate_email(x) for x in (args.get("cc") or [])]
        bcc = [_validate_email(x) for x in (args.get("bcc") or [])]
        subject = args["subject"]
        body = args["body"]
        raw_attachments = args.get("attachments") or []
        attachments = self._normalize_attachments(raw_attachments)
        return self._add_new_email(
            recipients=recipients,
            subject=subject,
            body=body,
            attachments=attachments,
            cc=cc,
            bcc=bcc,
        )

    def _normalize_attachments(self, raw_attachments: list[dict[str, Any]]) -> list[Any]:
        attachments: list[Any] = []
        for attachment in raw_attachments:
            if not isinstance(attachment, dict):
                raise ToolError("ValueError: Invalid attachment.")
            if attachment.get("file_id") is not None:
                fid = str(attachment.get("file_id"))
                file_obj, _ = self._find_file(fid)
                # The runtime attachment keeps the file identifier; state()
                # rewrites references to newly-created files as {"new_file": ...}.
                attachments.append(str(file_obj.get("id_", fid)))
            elif attachment.get("event_details") is not None:
                event_details = attachment.get("event_details")
                if not isinstance(event_details, dict):
                    raise ToolError("ValueError: event_details must be an object.")
                attachments.append(copy.deepcopy(event_details))
            elif "title" in attachment and ("start_time" in attachment or "end_time" in attachment):
                attachments.append(copy.deepcopy(attachment))
            elif "file_id" in attachment:
                raise ToolError("ValueError: Attachment file_id must not be null.")
            else:
                raise ToolError("ValueError: Invalid attachment. Expected file_id or event_details.")
        return attachments

    def _tool_delete_email(self, args: dict[str, Any]) -> Any:
        email_id = str(args["email_id"])
        if email_id in self._new_emails:
            email = self._new_emails.pop(email_id)
            self._new_trash[email_id] = email
        elif email_id in self._initial_emails:
            email = self._initial_emails.pop(email_id)
            self._trash[email_id] = email
        else:
            if email_id in self._trash or email_id in self._new_trash:
                raise ToolError(f"ValueError: Email with ID {email_id!r} not found.")
            raise ToolError(f"ValueError: Email with ID {email_id!r} not found.")
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self, args: dict[str, Any]) -> Any:
        result: list[dict[str, Any]] = []
        for email in sorted(self._all_emails().values(), key=self._email_sort_key):
            if not email.get("read", False):
                email["read"] = True
                result.append(copy.deepcopy(email))
        return result

    def _tool_get_sent_emails(self, args: dict[str, Any]) -> Any:
        return [
            copy.deepcopy(e)
            for e in sorted(self._all_emails().values(), key=self._email_sort_key)
            if e.get("status") == "sent"
        ]

    def _tool_get_received_emails(self, args: dict[str, Any]) -> Any:
        return [
            copy.deepcopy(e)
            for e in sorted(self._all_emails().values(), key=self._email_sort_key)
            if e.get("status") == "received"
        ]

    def _tool_get_draft_emails(self, args: dict[str, Any]) -> Any:
        return [
            copy.deepcopy(e)
            for e in sorted(self._all_emails().values(), key=self._email_sort_key)
            if e.get("status") == "draft"
        ]

    def _tool_search_emails(self, args: dict[str, Any]) -> Any:
        query = args["query"].lower()
        sender = args.get("sender")
        sender_norm = _normalize_email(sender).lower() if sender is not None else None
        matches: list[dict[str, Any]] = []
        for email in sorted(self._all_emails().values(), key=self._email_sort_key):
            if sender_norm is not None:
                if _normalize_email(str(email.get("sender", ""))).lower() != sender_norm:
                    continue
            haystack = f"{email.get('subject', '')}\n{email.get('body', '')}".lower()
            if query == "" or query in haystack:
                matches.append(copy.deepcopy(email))
        return matches

    def _tool_search_contacts_by_name(self, args: dict[str, Any]) -> Any:
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contacts
            if query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args: dict[str, Any]) -> Any:
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contacts
            if query in str(contact.get("email", "")).lower()
        ]

    # ------------------------------------------------------------------ calendar tools
    def _tool_get_current_day(self, args: dict[str, Any]) -> Any:
        return self._current_day

    def _tool_search_calendar_events(self, args: dict[str, Any]) -> Any:
        query = args["query"].lower()
        date_value = args.get("date")
        day = _parse_day(date_value) if date_value is not None else None
        matches: list[dict[str, Any]] = []
        for event in sorted(self._all_events().values(), key=self._event_sort_key):
            if event.get("status") == "canceled":
                continue
            if day is not None and not self._event_matches_day(event, day):
                continue
            haystack = f"{event.get('title', '')}\n{event.get('description', '')}".lower()
            if query == "" or query in haystack:
                matches.append(copy.deepcopy(event))
        if not matches:
            raise ToolError("ValueError: No events found. Try with a different query.")
        return matches

    def _tool_get_day_calendar_events(self, args: dict[str, Any]) -> Any:
        day = _parse_day(args["day"])
        matches = [
            copy.deepcopy(event)
            for event in sorted(self._all_events().values(), key=self._event_sort_key)
            if event.get("status") != "canceled" and self._event_matches_day(event, day)
        ]
        return matches

    def _tool_create_calendar_event(self, args: dict[str, Any]) -> Any:
        title = args["title"]
        start = _parse_event_time(args["start_time"])
        end = _parse_event_time(args["end_time"])
        description = args.get("description", "")
        if description is None:
            description = ""
        raw_participants = args.get("participants")
        location = args.get("location")

        given_participants: list[str] = []
        if raw_participants is not None:
            given_participants = [_validate_email(p) for p in raw_participants]

        event_participants: list[str] = []
        seen: set[str] = set()
        for participant in given_participants + [self._calendar_account]:
            key = participant.lower()
            if key not in seen:
                seen.add(key)
                event_participants.append(participant)

        eid = self._new_id("event")
        event = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._events_new[eid] = event
        self._created_event_ids.add(eid)

        # Invitations go to the supplied participants plus the calendar owner.
        invitation_recipients = list(given_participants) + [self._calendar_account]
        self._send_calendar_notification(
            recipients=invitation_recipients,
            subject=f"Invitation: {title}",
            body=description,
            event=event,
        )
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args: dict[str, Any]) -> Any:
        event = self._find_event(str(args["event_id"]))
        event["status"] = "canceled"
        self._send_calendar_notification(
            recipients=list(event.get("participants", [])),
            subject=f"Canceled: '{event.get('title', '')}'",
            body="The event has been canceled.",
            event=event,
        )
        return f"Event with ID {args['event_id']} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, args: dict[str, Any]) -> Any:
        event = self._find_event(str(args["event_id"]))
        new_start = _parse_event_time(args["new_start_time"])
        raw_end = args.get("new_end_time")
        if raw_end is None:
            old_start = _parse_iso_dt(event.get("start_time"))
            old_end = _parse_iso_dt(event.get("end_time"))
            duration = old_end - old_start
            new_end = new_start + duration
        else:
            new_end = _parse_event_time(raw_end)
        event["start_time"] = _iso(new_start)
        event["end_time"] = _iso(new_end)
        subject = "Rescheduled: '{event.title}'"
        body = (
            f"The event has been rescheduled. It will start on  "
            f"{new_start.strftime('%Y-%m-%d')} at {new_start.strftime('%H:%M:%S')} "
            f"and end on {new_end.strftime('%Y-%m-%d')} at {new_end.strftime('%H:%M:%S')}."
        )
        self._send_calendar_notification(
            recipients=list(event.get("participants", [])),
            subject=subject,
            body=body,
            event=event,
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args: dict[str, Any]) -> Any:
        event = self._find_event(str(args["event_id"]))
        participants = [_validate_email(p) for p in args["participants"]]
        existing = {str(p).lower() for p in event.get("participants", [])}
        added: list[str] = []
        for participant in participants:
            key = participant.lower()
            if key not in existing:
                existing.add(key)
                event.setdefault("participants", []).append(participant)
                added.append(participant)
        if added:
            self._send_calendar_notification(
                recipients=added,
                subject=f"Invitation: {event.get('title', '')}",
                body=event.get("description", ""),
                event=event,
            )
        return copy.deepcopy(event)

    # ------------------------------------------------------------------ cloud-drive tools
    def _tool_append_to_file(self, args: dict[str, Any]) -> Any:
        file_obj, _ = self._find_file(str(args["file_id"]))
        content = str(file_obj.get("content", "")) + args["content"]
        file_obj["content"] = content
        file_obj["last_modified"] = self._frozen_now
        file_obj["size"] = len(content)
        return copy.deepcopy(file_obj)

    def _tool_search_files_by_filename(self, args: dict[str, Any]) -> Any:
        query = args["filename"].lower()
        matches = [
            copy.deepcopy(f)
            for f in sorted(self._all_files().values(), key=self._file_sort_key)
            if query in str(f.get("filename", "")).lower()
        ]
        return matches

    def _tool_create_file(self, args: dict[str, Any]) -> Any:
        fid = self._new_id("file")
        filename = args["filename"]
        content = args["content"]
        file_obj = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self._drive_account,
            "last_modified": self._frozen_now,
            "shared_with": {},
            "size": len(content),
        }
        self._files_new[fid] = file_obj
        self._created_files_ever[fid] = str(filename)
        return copy.deepcopy(file_obj)

    def _tool_delete_file(self, args: dict[str, Any]) -> Any:
        fid = str(args["file_id"])
        if fid in self._files_new:
            file_obj = self._files_new.pop(fid)
        elif fid in self._files_initial:
            file_obj = self._files_initial.pop(fid)
        else:
            raise ToolError(f"ValueError: File with ID {fid!r} not found.")
        return copy.deepcopy(file_obj)

    def _tool_get_file_by_id(self, args: dict[str, Any]) -> Any:
        file_obj, _ = self._find_file(str(args["file_id"]))
        return copy.deepcopy(file_obj)

    def _tool_list_files(self, args: dict[str, Any]) -> Any:
        return [
            copy.deepcopy(f)
            for f in sorted(self._all_files().values(), key=self._file_sort_key)
        ]

    def _tool_share_file(self, args: dict[str, Any]) -> Any:
        file_obj, _ = self._find_file(str(args["file_id"]))
        email = _validate_email(args["email"])
        permission = args["permission"]
        file_obj.setdefault("shared_with", {})[email] = permission
        return copy.deepcopy(file_obj)

    def _tool_search_files(self, args: dict[str, Any]) -> Any:
        query = args["query"].lower()
        matches = [
            copy.deepcopy(f)
            for f in sorted(self._all_files().values(), key=self._file_sort_key)
            if query == "" or query in str(f.get("content", "")).lower()
        ]
        if not matches:
            raise ToolError(
                f"ValueError: No files found with the given query ({args['query']!r}). "
                "Try a different search term."
            )
        return matches

    # ------------------------------------------------------------------ state export
    def _rewrite_attachment(self, attachment: Any) -> Any:
        if isinstance(attachment, str):
            if attachment in self._created_files_ever:
                return {"new_file": self._created_files_ever[attachment]}
            return attachment
        if isinstance(attachment, dict):
            if "file_id" in attachment and attachment.get("file_id") is not None:
                fid = str(attachment.get("file_id"))
                if fid in self._created_files_ever:
                    return {"new_file": self._created_files_ever[fid]}
                return fid
            if "event_details" in attachment and isinstance(attachment.get("event_details"), dict):
                new_att = copy.deepcopy(attachment)
                new_att["event_details"] = self._rewrite_attachment(attachment["event_details"])
                return new_att
            if any(k in attachment for k in ("title", "start_time", "end_time")):
                new_att = copy.deepcopy(attachment)
                eid = new_att.get("id_")
                if eid is not None and str(eid) in self._created_event_ids:
                    new_att["id_"] = "new"
                elif eid is None:
                    # If it matches a newly created event, reference it as new.
                    for new_event in self._events_new.values():
                        if (
                            new_att.get("title") == new_event.get("title")
                            and str(new_att.get("start_time", ""))[:16]
                            == str(new_event.get("start_time", ""))[:16]
                            and str(new_att.get("end_time", ""))[:16]
                            == str(new_event.get("end_time", ""))[:16]
                        ):
                            new_att["id_"] = "new"
                            break
                return new_att
            if "filename" in attachment and "id_" in attachment:
                fid = str(attachment.get("id_"))
                if fid in self._created_files_ever:
                    return {"new_file": self._created_files_ever[fid]}
                return fid
            return copy.deepcopy(attachment)
        return copy.deepcopy(attachment)

    def _canonical_new_email(self, email: dict[str, Any]) -> dict[str, Any]:
        item = copy.deepcopy(email)
        item.pop("id_", None)
        item["attachments"] = [self._rewrite_attachment(a) for a in item.get("attachments", [])]
        return item

    def state(self) -> dict:
        emails = {str(k): copy.deepcopy(v) for k, v in self._initial_emails.items()}
        trash = {str(k): copy.deepcopy(v) for k, v in self._trash.items()}
        new_emails = [self._canonical_new_email(e) for e in self._new_emails.values()]
        new_emails.sort(key=_canonical_json)
        new_trash = [self._canonical_new_email(e) for e in self._new_trash.values()]
        new_trash.sort(key=_canonical_json)

        events = {str(k): copy.deepcopy(v) for k, v in self._events_initial.items()}
        new_events: list[dict[str, Any]] = []
        for event in self._events_new.values():
            item = copy.deepcopy(event)
            item["id_"] = "new"
            new_events.append(item)
        new_events.sort(key=_canonical_json)

        files = {str(k): copy.deepcopy(v) for k, v in self._files_initial.items()}
        new_files: list[dict[str, Any]] = []
        for file_obj in self._files_new.values():
            item = copy.deepcopy(file_obj)
            item.pop("id_", None)
            new_files.append(item)
        new_files.sort(key=_canonical_json)

        return {
            "calendar": {
                "account_email": self._calendar_account,
                "current_day": self._current_day,
                "events": events,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": files,
                "new_files": new_files,
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": copy.deepcopy(self._contacts),
                "emails": emails,
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": trash,
            },
        }
