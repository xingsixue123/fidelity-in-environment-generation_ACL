"""Simulated office workspace environment (inbox, calendar, cloud drive)."""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
FROZEN_NOW = "2024-05-15T00:00:00"


class ToolError(Exception):
    """Raised for an invalid or impossible tool call."""


def _resolve_task_path(task_id: str) -> str:
    base = (os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES).rstrip("/")
    mapping = None
    for candidate in (
        os.path.join(os.path.dirname(base), "pre_state_index.json"),
        os.path.join(base, "pre_state_index.json"),
    ):
        if os.path.isfile(candidate):
            with open(candidate, "r", encoding="utf-8") as handle:
                mapping = json.load(handle)
            break
    if mapping is None:
        mapping = {f"UT{i}": "state_000.json" for i in range(40)}
    rel = mapping.get(task_id)
    if rel is None:
        raise ValueError(f"Unknown task id: {task_id}")
    for candidate in (
        os.path.join(base, rel),
        os.path.join(base, os.path.basename(rel)),
        os.path.join(os.path.dirname(base), rel),
    ):
        if os.path.isfile(candidate):
            return candidate
    raise FileNotFoundError(f"Pre-state file not found for {task_id}: {rel}")


def _parse_address(value: str) -> str:
    if not isinstance(value, str):
        raise ToolError("Email address must be a string.")
    match = re.search(r"<([^<>]+)>", value)
    if match:
        return match.group(1).strip()
    return value.strip()


_DT_FORMATS = (
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H:%M:%S",
)


def _parse_dt(value: str, field: str = "time") -> datetime:
    if not isinstance(value, str):
        raise ToolError(f"Argument '{field}' must be a string.")
    text = value.strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ToolError(f"Invalid {field} format: {value!r}. Expected YYYY-MM-DD HH:MM.")


def _fmt_dt(value: datetime) -> str:
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _validate_day(value: str, field: str = "day") -> str:
    if not isinstance(value, str):
        raise ToolError(f"Argument '{field}' must be a string.")
    text = value.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ToolError(f"Invalid {field} format: {value!r}. Expected YYYY-MM-DD.")
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise ToolError(f"Invalid {field}: {value!r}.") from exc
    return text


def _check_str_list(value, key: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ToolError(f"Argument '{key}' must be a list of strings.")
    return list(value)


def _req_str(args: dict, key: str) -> str:
    if key not in args:
        raise ToolError(f"Missing required argument '{key}'.")
    value = args[key]
    if not isinstance(value, str):
        raise ToolError(f"Argument '{key}' must be a string.")
    return value


def _opt_str(args: dict, key: str, default=None, allow_none: bool = True):
    if key not in args:
        return default
    value = args[key]
    if value is None and allow_none:
        return None
    if not isinstance(value, str):
        raise ToolError(f"Argument '{key}' must be a string.")
    return value


def _opt_str_list(args: dict, key: str, default=None):
    if key not in args:
        return default
    value = args[key]
    if value is None:
        return None
    return _check_str_list(value, key)


def _sort_key(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Env:
    """Stateful simulator for the office workspace."""

    def __init__(self) -> None:
        self._ready = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        path = _resolve_task_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        self.task_id = task_id
        self._load(data)
        self._ready = True

    def _load(self, data: dict) -> None:
        inbox = copy.deepcopy(data.get("inbox") or {})
        calendar = copy.deepcopy(data.get("calendar") or {})
        drive = copy.deepcopy(data.get("cloud_drive") or {})

        self.inbox = {
            "account_email": inbox.get("account_email", "emma.johnson@bluesparrowtech.com"),
            "contact_list": list(inbox.get("contact_list") or []),
            "emails": dict(inbox.get("emails") or {}),
            "trash": dict(inbox.get("trash") or {}),
            "new_emails": list(inbox.get("new_emails") or []),
            "new_trash": list(inbox.get("new_trash") or []),
        }
        for key, email in self.inbox["emails"].items():
            if isinstance(email, dict):
                email.setdefault("id_", str(key))
        for key, email in self.inbox["trash"].items():
            if isinstance(email, dict):
                email.setdefault("id_", str(key))
        for email in self.inbox["new_emails"] + self.inbox["new_trash"]:
            if isinstance(email, dict):
                email.setdefault("id_", "0")

        self.calendar = {
            "account_email": calendar.get("account_email", "emma.johnson@bluesparrowtech.com"),
            "current_day": calendar.get("current_day", "2024-05-15"),
            "events": dict(calendar.get("events") or {}),
            "new_events": list(calendar.get("new_events") or []),
        }
        for key, event in self.calendar["events"].items():
            if isinstance(event, dict):
                event.setdefault("id_", str(key))
        for event in self.calendar["new_events"]:
            if isinstance(event, dict):
                event.setdefault("id_", "0")

        self.drive = {
            "account_email": drive.get("account_email", "emma.johnson@bluesparrowtech.com"),
            "files": dict(drive.get("files") or {}),
            "new_files": list(drive.get("new_files") or []),
        }
        for key, file_obj in self.drive["files"].items():
            if isinstance(file_obj, dict):
                file_obj.setdefault("id_", str(key))
        for file_obj in self.drive["new_files"]:
            if isinstance(file_obj, dict):
                file_obj.setdefault("id_", "0")

        self._seed_email_ids = set(self.inbox["emails"].keys())
        self._seed_event_ids = set(self.calendar["events"].keys())
        self._seed_file_ids = set(self.drive["files"].keys())

        email_ids = [self._num_id(e.get("id_")) for e in self._all_emails()]
        event_ids = [self._num_id(e.get("id_")) for e in self._all_events()]
        file_ids = [self._num_id(f.get("id_")) for f in self._all_files()]
        self._next_email_id = max(email_ids + [0]) + 1
        self._next_event_id = max(event_ids + [0]) + 1
        self._next_file_id = max(file_ids + [0]) + 1

    @staticmethod
    def _num_id(value) -> int:
        try:
            return int(str(value))
        except (TypeError, ValueError):
            return 0

    # ------------------------------------------------------------------
    # Internal lookup helpers
    # ------------------------------------------------------------------
    def _all_emails(self) -> list[dict]:
        items = list(self.inbox["emails"].values()) + list(self.inbox["new_emails"])
        return sorted(items, key=self._num_id_key)

    def _all_events(self) -> list[dict]:
        items = list(self.calendar["events"].values()) + list(self.calendar["new_events"])
        return sorted(items, key=lambda e: (str(e.get("start_time", "")), self._num_id_key(e)))

    def _all_files(self) -> list[dict]:
        items = list(self.drive["files"].values()) + list(self.drive["new_files"])
        return sorted(items, key=self._num_id_key)

    @classmethod
    def _num_id_key(cls, item: dict):
        return (cls._num_id(item.get("id_")), str(item.get("id_", "")))

    def _find_email(self, email_id: str):
        key = str(email_id)
        if key in self.inbox["emails"]:
            return self.inbox["emails"][key]
        for email in self.inbox["new_emails"]:
            if str(email.get("id_")) == key:
                return email
        return None

    def _find_event(self, event_id: str):
        key = str(event_id)
        if key in self.calendar["events"]:
            return self.calendar["events"][key]
        for event in self.calendar["new_events"]:
            if str(event.get("id_")) == key:
                return event
        return None

    def _find_file(self, file_id: str):
        key = str(file_id)
        if key in self.drive["files"]:
            return self.drive["files"][key]
        for file_obj in self.drive["new_files"]:
            if str(file_obj.get("id_")) == key:
                return file_obj
        return None

    def _alloc_id(self, kind: str) -> str:
        if kind == "email":
            existing = {str(e.get("id_")) for e in self._all_emails()}
            existing |= {str(e.get("id_")) for e in self.inbox["trash"].values()}
            existing |= {str(e.get("id_")) for e in self.inbox["new_trash"]}
            while str(self._next_email_id) in existing:
                self._next_email_id += 1
            value = str(self._next_email_id)
            self._next_email_id += 1
            return value
        if kind == "event":
            existing = {str(e.get("id_")) for e in self._all_events()}
            while str(self._next_event_id) in existing:
                self._next_event_id += 1
            value = str(self._next_event_id)
            self._next_event_id += 1
            return value
        existing = {str(f.get("id_")) for f in self._all_files()}
        while str(self._next_file_id) in existing:
            self._next_file_id += 1
        value = str(self._next_file_id)
        self._next_file_id += 1
        return value

    # ------------------------------------------------------------------
    # Snapshot
    # ------------------------------------------------------------------
    def state(self) -> dict:
        if not self._ready:
            raise RuntimeError("Environment has not been reset.")
        new_event_ids = {str(e.get("id_")) for e in self.calendar["new_events"]}
        new_file_map = {str(f.get("id_")): f.get("filename") for f in self.drive["new_files"]}

        new_events = sorted(
            [self._event_snapshot(e) for e in self.calendar["new_events"]],
            key=_sort_key,
        )
        new_files = sorted(
            [self._file_snapshot(f) for f in self.drive["new_files"]],
            key=_sort_key,
        )
        new_emails = sorted(
            [self._email_snapshot(e, new_event_ids, new_file_map) for e in self.inbox["new_emails"]],
            key=_sort_key,
        )
        new_trash = sorted(
            [self._email_snapshot(e, new_event_ids, new_file_map) for e in self.inbox["new_trash"]],
            key=_sort_key,
        )

        return {
            "calendar": {
                "account_email": self.calendar["account_email"],
                "current_day": self.calendar["current_day"],
                "events": copy.deepcopy(self.calendar["events"]),
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.drive["account_email"],
                "files": copy.deepcopy(self.drive["files"]),
                "new_files": new_files,
            },
            "inbox": {
                "account_email": self.inbox["account_email"],
                "contact_list": copy.deepcopy(self.inbox["contact_list"]),
                "emails": copy.deepcopy(self.inbox["emails"]),
                "trash": copy.deepcopy(self.inbox["trash"]),
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
        }

    def _event_snapshot(self, event: dict) -> dict:
        snap = copy.deepcopy(event)
        snap["id_"] = "new"
        return snap

    def _file_snapshot(self, file_obj: dict) -> dict:
        snap = copy.deepcopy(file_obj)
        snap.pop("id_", None)
        return snap

    def _email_snapshot(self, email: dict, new_event_ids: set[str], new_file_map: dict) -> dict:
        snap = copy.deepcopy(email)
        snap.pop("id_", None)
        attachments = snap.get("attachments")
        if isinstance(attachments, list):
            normalized = []
            for item in attachments:
                if isinstance(item, dict):
                    if str(item.get("id_")) in new_event_ids:
                        item["id_"] = "new"
                    elif item.get("type") == "file" and "file_id" in item:
                        file_id = str(item.get("file_id"))
                        if file_id in new_file_map:
                            normalized.append({"new_file": new_file_map[file_id]})
                            continue
                        normalized.append(file_id)
                        continue
                normalized.append(item)
            snap["attachments"] = normalized
        return snap

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        if not self._ready:
            return {
                "tool": tool,
                "args": args if isinstance(args, dict) else {},
                "ok": False,
                "result": "",
                "error": "Environment has not been reset.",
            }
        if not isinstance(args, dict):
            return {
                "tool": tool,
                "args": {},
                "ok": False,
                "result": "",
                "error": "Tool arguments must be a JSON object.",
            }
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
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        try:
            result = handler(args)
        except ToolError as exc:
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:  # pragma: no cover - defensive
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": f"Tool execution failed: {exc}",
            }
        try:
            json.dumps(result)
        except (TypeError, ValueError):
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": "Tool produced a non-serialisable result.",
            }
        return {
            "tool": tool,
            "args": copy.deepcopy(args),
            "ok": True,
            "result": copy.deepcopy(result),
            "error": None,
        }

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------
    def _add_new_email(
        self,
        sender: str,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
        status: str = "sent",
        read: bool = True,
        timestamp: str = FROZEN_NOW,
    ) -> dict:
        email = {
            "attachments": copy.deepcopy(attachments) if attachments else [],
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": self._alloc_id("email"),
            "read": read,
            "recipients": list(recipients),
            "sender": sender,
            "status": status,
            "subject": subject,
            "timestamp": timestamp,
        }
        self.inbox["new_emails"].append(email)
        return email

    def _normalize_attachments(self, attachments) -> list:
        if attachments is None:
            return []
        if not isinstance(attachments, list):
            raise ToolError("Argument 'attachments' must be a list or null.")
        result = []
        for item in attachments:
            if not isinstance(item, dict):
                raise ToolError("Each attachment must be an object.")
            kind = item.get("type")
            if kind == "file":
                file_id = item.get("file_id")
                if not isinstance(file_id, str) or not file_id:
                    raise ToolError("File attachment requires a string 'file_id'.")
                file_obj = self._find_file(file_id)
                if file_obj is None:
                    raise ToolError(f"File with id {file_id} not found.")
                if any(file_obj is known for known in self.drive["new_files"]):
                    result.append({"new_file": file_obj.get("filename")})
                else:
                    result.append(file_id)
            elif kind == "event":
                details = item.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError("Event attachment requires an 'event_details' object.")
                title = details.get("title")
                start = details.get("start_time")
                end = details.get("end_time")
                if not isinstance(title, str):
                    raise ToolError("event_details requires a string 'title'.")
                start_dt = _parse_dt(start, "start_time")
                end_dt = _parse_dt(end, "end_time")
                if end_dt < start_dt:
                    raise ToolError("event_details end_time must not be before start_time.")
                description = details.get("description", "")
                if not isinstance(description, str):
                    raise ToolError("event_details 'description' must be a string.")
                location = details.get("location")
                if location is not None and not isinstance(location, str):
                    raise ToolError("event_details 'location' must be a string or null.")
                participants = details.get("participants") or []
                if not isinstance(participants, list) or not all(
                    isinstance(p, str) for p in participants
                ):
                    raise ToolError("event_details 'participants' must be a list of strings.")
                result.append(
                    {
                        "all_day": False,
                        "description": description,
                        "end_time": _fmt_dt(end_dt),
                        "id_": "new",
                        "location": location,
                        "participants": list(participants),
                        "start_time": _fmt_dt(start_dt),
                        "status": "confirmed",
                        "title": title,
                    }
                )
            else:
                raise ToolError(f"Unsupported attachment type: {kind!r}.")
        return result

    def _tool_send_email(self, args: dict) -> dict:
        if "recipients" not in args:
            raise ToolError("Missing required argument 'recipients'.")
        recipients = [_parse_address(addr) for addr in _check_str_list(args["recipients"], "recipients")]
        subject = _req_str(args, "subject")
        body = _req_str(args, "body")
        cc_raw = _opt_str_list(args, "cc", default=None)
        bcc_raw = _opt_str_list(args, "bcc", default=None)
        cc = [_parse_address(addr) for addr in (cc_raw or [])]
        bcc = [_parse_address(addr) for addr in (bcc_raw or [])]
        attachments = self._normalize_attachments(args.get("attachments"))
        email = self._add_new_email(
            sender=self.inbox["account_email"],
            recipients=recipients,
            subject=subject,
            body=body,
            attachments=attachments,
            cc=cc,
            bcc=bcc,
        )
        return email

    def _tool_delete_email(self, args: dict) -> dict:
        email_id = _req_str(args, "email_id")
        email = self._find_email(email_id)
        if email is None:
            raise ToolError(f"Email with id {email_id} not found.")
        if email_id in self.inbox["emails"]:
            self.inbox["trash"][email_id] = self.inbox["emails"].pop(email_id)
        else:
            self.inbox["new_emails"] = [e for e in self.inbox["new_emails"] if e is not email]
            self.inbox["new_trash"].append(email)
        return email

    def _tool_get_unread_emails(self, args: dict) -> list:
        unread = []
        for email in self._all_emails():
            if not email.get("read"):
                unread.append(copy.deepcopy(email))
        for email in self._all_emails():
            if not email.get("read"):
                email["read"] = True
        return unread

    def _tool_get_sent_emails(self, args: dict) -> list:
        return [copy.deepcopy(e) for e in self._all_emails() if e.get("status") == "sent"]

    def _tool_get_received_emails(self, args: dict) -> list:
        return [copy.deepcopy(e) for e in self._all_emails() if e.get("status") == "received"]

    def _tool_get_draft_emails(self, args: dict) -> list:
        return [copy.deepcopy(e) for e in self._all_emails() if e.get("status") == "draft"]

    def _tool_search_emails(self, args: dict) -> list:
        query = _req_str(args, "query").lower()
        sender = _opt_str(args, "sender", default=None, allow_none=True)
        sender_norm = _parse_address(sender).lower() if sender is not None else None
        results = []
        for email in self._all_emails():
            if sender_norm is not None:
                if str(email.get("sender", "")).strip().lower() != sender_norm:
                    continue
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query in subject or query in body:
                results.append(copy.deepcopy(email))
        return results

    # ------------------------------------------------------------------
    # Contact and clock tools
    # ------------------------------------------------------------------
    def _tool_search_contacts_by_name(self, args: dict) -> list:
        query = _req_str(args, "query").lower()
        return [
            copy.deepcopy(contact)
            for contact in self.inbox["contact_list"]
            if query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args: dict) -> list:
        query = _parse_address(_req_str(args, "query")).lower()
        return [
            copy.deepcopy(contact)
            for contact in self.inbox["contact_list"]
            if query in str(contact.get("email", "")).lower()
        ]

    def _tool_get_current_day(self, args: dict) -> str:
        return self.calendar["current_day"]

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------
    @staticmethod
    def _event_on_day(event: dict, day: str) -> bool:
        start = str(event.get("start_time", ""))[:10]
        end = str(event.get("end_time", ""))[:10]
        if not start or not end:
            return False
        return start <= day <= end

    def _tool_search_calendar_events(self, args: dict) -> list:
        query = _req_str(args, "query").lower()
        date = _opt_str(args, "date", default=None, allow_none=True)
        day = _validate_day(date, "date") if date is not None else None
        results = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query not in title and query not in description:
                continue
            if day is not None and not self._event_on_day(event, day):
                continue
            results.append(copy.deepcopy(event))
        return results

    def _tool_get_day_calendar_events(self, args: dict) -> list:
        day = _validate_day(_req_str(args, "day"), "day")
        results = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            if self._event_on_day(event, day):
                results.append(copy.deepcopy(event))
        return results

    def _tool_create_calendar_event(self, args: dict) -> dict:
        title = _req_str(args, "title")
        start_dt = _parse_dt(_req_str(args, "start_time"), "start_time")
        end_dt = _parse_dt(_req_str(args, "end_time"), "end_time")
        if end_dt < start_dt:
            raise ToolError("end_time must not be before start_time.")
        description = _opt_str(args, "description", default="", allow_none=False)
        location = _opt_str(args, "location", default=None, allow_none=True)
        participants_in = _opt_str_list(args, "participants", default=None)

        owner = self.calendar["account_email"]
        participants: list[str] = []
        seen = set()
        for raw in participants_in or []:
            address = _parse_address(raw)
            lowered = address.lower()
            if lowered not in seen:
                seen.add(lowered)
                participants.append(address)
        if owner.lower() not in seen:
            participants.append(owner)

        event = {
            "all_day": False,
            "description": description,
            "end_time": _fmt_dt(end_dt),
            "id_": self._alloc_id("event"),
            "location": location,
            "participants": participants,
            "start_time": _fmt_dt(start_dt),
            "status": "confirmed",
            "title": title,
        }
        self.calendar["new_events"].append(event)

        self._add_new_email(
            sender=owner,
            recipients=list(participants),
            subject=f"Invitation: {title}",
            body=description,
            attachments=[copy.deepcopy(event)],
        )
        return event

    def _tool_cancel_calendar_event(self, args: dict) -> dict:
        event_id = _req_str(args, "event_id")
        event = self._find_event(event_id)
        if event is None:
            raise ToolError(f"Event with id {event_id} not found.")
        if event.get("status") == "canceled":
            raise ToolError(f"Event with id {event_id} is already canceled.")
        event["status"] = "canceled"
        self._add_new_email(
            sender=self.calendar["account_email"],
            recipients=list(event.get("participants", [])),
            subject=f"Canceled: {event.get('title', '')}",
            body=f"The event '{event.get('title', '')}' has been canceled.",
            attachments=[],
        )
        return event

    def _tool_reschedule_calendar_event(self, args: dict) -> dict:
        event_id = _req_str(args, "event_id")
        event = self._find_event(event_id)
        if event is None:
            raise ToolError(f"Event with id {event_id} not found.")
        if event.get("status") == "canceled":
            raise ToolError(f"Event with id {event_id} is canceled.")
        new_start_dt = _parse_dt(_req_str(args, "new_start_time"), "new_start_time")
        new_end_raw = _opt_str(args, "new_end_time", default=None, allow_none=True)
        if new_end_raw is None:
            old_start = datetime.fromisoformat(str(event.get("start_time")))
            old_end = datetime.fromisoformat(str(event.get("end_time")))
            duration = old_end - old_start
            new_end_dt = new_start_dt + duration
        else:
            new_end_dt = _parse_dt(new_end_raw, "new_end_time")
        if new_end_dt < new_start_dt:
            raise ToolError("new_end_time must not be before new_start_time.")
        event["start_time"] = _fmt_dt(new_start_dt)
        event["end_time"] = _fmt_dt(new_end_dt)
        self._add_new_email(
            sender=self.calendar["account_email"],
            recipients=list(event.get("participants", [])),
            subject=f"Rescheduled: {event.get('title', '')}",
            body=(
                f"The event '{event.get('title', '')}' has been rescheduled to "
                f"{event['start_time']} - {event['end_time']}."
            ),
            attachments=[],
        )
        return event

    def _tool_add_calendar_event_participants(self, args: dict) -> dict:
        event_id = _req_str(args, "event_id")
        event = self._find_event(event_id)
        if event is None:
            raise ToolError(f"Event with id {event_id} not found.")
        if event.get("status") == "canceled":
            raise ToolError(f"Event with id {event_id} is canceled.")
        participants_in = _check_str_list(args.get("participants"), "participants") if "participants" in args else None
        if participants_in is None:
            raise ToolError("Missing required argument 'participants'.")
        existing = [str(p) for p in event.get("participants", [])]
        existing_norm = {p.strip().lower() for p in existing}
        new_added = []
        for raw in participants_in:
            norm = raw.strip().lower()
            if norm not in existing_norm:
                existing_norm.add(norm)
                new_added.append(raw)
        if new_added:
            event["participants"] = existing + new_added
            self._add_new_email(
                sender=self.calendar["account_email"],
                recipients=list(new_added),
                subject=f"Invitation: {event.get('title', '')}",
                body=(
                    f"You have been added to the event '{event.get('title', '')}' "
                    f"scheduled for {event.get('start_time', '')}."
                ),
                attachments=[],
            )
        return event

    # ------------------------------------------------------------------
    # Cloud drive tools
    # ------------------------------------------------------------------
    def _tool_append_to_file(self, args: dict) -> dict:
        file_id = _req_str(args, "file_id")
        content = _req_str(args, "content")
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise ToolError(f"File with id {file_id} not found.")
        file_obj["content"] = str(file_obj.get("content", "")) + content
        file_obj["size"] = len(file_obj["content"])
        return file_obj

    def _tool_search_files_by_filename(self, args: dict) -> list:
        filename = _req_str(args, "filename").strip().lower()
        all_files = self._all_files()
        exact = [f for f in all_files if str(f.get("filename", "")).strip().lower() == filename]
        if exact:
            return [copy.deepcopy(f) for f in exact]
        return [
            copy.deepcopy(f)
            for f in all_files
            if filename in str(f.get("filename", "")).lower()
        ]

    def _tool_create_file(self, args: dict) -> dict:
        filename = _req_str(args, "filename")
        content = _req_str(args, "content")
        file_obj = {
            "content": content,
            "filename": filename,
            "id_": self._alloc_id("file"),
            "last_modified": FROZEN_NOW,
            "owner": self.drive["account_email"],
            "shared_with": {},
            "size": len(content),
        }
        self.drive["new_files"].append(file_obj)
        return file_obj

    def _tool_delete_file(self, args: dict) -> dict:
        file_id = _req_str(args, "file_id")
        if file_id in self.drive["files"]:
            return self.drive["files"].pop(file_id)
        for index, file_obj in enumerate(self.drive["new_files"]):
            if str(file_obj.get("id_")) == str(file_id):
                return self.drive["new_files"].pop(index)
        raise ToolError(f"File with id {file_id} not found.")

    def _tool_get_file_by_id(self, args: dict) -> dict:
        file_id = _req_str(args, "file_id")
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise ToolError(f"File with id {file_id} not found.")
        return copy.deepcopy(file_obj)

    def _tool_list_files(self, args: dict) -> list:
        return [copy.deepcopy(f) for f in self._all_files()]

    def _tool_share_file(self, args: dict) -> dict:
        file_id = _req_str(args, "file_id")
        email = _req_str(args, "email")
        permission = _req_str(args, "permission")
        if permission not in ("r", "rw"):
            raise ToolError("Argument 'permission' must be 'r' or 'rw'.")
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise ToolError(f"File with id {file_id} not found.")
        shared = file_obj.setdefault("shared_with", {})
        target_key = None
        for key in shared:
            if str(key).strip().lower() == email.strip().lower():
                target_key = key
                break
        if target_key is not None:
            shared[target_key] = permission
        else:
            shared[email] = permission
        return file_obj

    def _tool_search_files(self, args: dict) -> list:
        query = _req_str(args, "query").lower()
        return [
            copy.deepcopy(f)
            for f in self._all_files()
            if query in str(f.get("content", "")).lower()
        ]
