"""A deterministic, in-memory simulator for the mailbox / calendar / drive workspace.

The environment is intentionally self contained: it only reads the task pre-state
that ``reset`` is asked for.  All mutation happens in memory.
"""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# The supplied benchmark has one common starting state.  Keeping the mapping here
# also makes the module usable when the index file is not available.
TASK_TO_STATE_FILE = {f"UT{i}": "state_000.json" for i in range(40)}


class ToolError(Exception):
    """An error that should be returned to the caller as a tool error."""


_STR = {"type": "string"}
_STR_ARRAY = {"type": "array", "items": {"type": "string"}}
_NULLABLE_STR = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_NULLABLE_STR_ARRAY = {
    "anyOf": [
        {"type": "array", "items": {"type": "string"}},
        {"type": "null"},
    ]
}


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "send_email": {
        "type": "object",
        "required": ["recipients", "subject", "body"],
        "properties": {
            "recipients": _STR_ARRAY,
            "subject": _STR,
            "body": _STR,
            "attachments": {
                "anyOf": [
                    {"type": "array", "items": {"type": "object"}},
                    {"type": "null"},
                ]
            },
            "cc": _NULLABLE_STR_ARRAY,
            "bcc": _NULLABLE_STR_ARRAY,
        },
    },
    "delete_email": {
        "type": "object",
        "required": ["email_id"],
        "properties": {"email_id": _STR},
    },
    "get_unread_emails": {"type": "object", "properties": {}},
    "get_sent_emails": {"type": "object", "properties": {}},
    "get_received_emails": {"type": "object", "properties": {}},
    "get_draft_emails": {"type": "object", "properties": {}},
    "search_emails": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR, "sender": _NULLABLE_STR},
    },
    "search_contacts_by_name": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
    "search_contacts_by_email": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
    "get_current_day": {"type": "object", "properties": {}},
    "search_calendar_events": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR, "date": _NULLABLE_STR},
    },
    "get_day_calendar_events": {
        "type": "object",
        "required": ["day"],
        "properties": {"day": _STR},
    },
    "create_calendar_event": {
        "type": "object",
        "required": ["title", "start_time", "end_time"],
        "properties": {
            "title": _STR,
            "start_time": _STR,
            "end_time": _STR,
            "description": _STR,
            "participants": _NULLABLE_STR_ARRAY,
            "location": _NULLABLE_STR,
        },
    },
    "cancel_calendar_event": {
        "type": "object",
        "required": ["event_id"],
        "properties": {"event_id": _STR},
    },
    "reschedule_calendar_event": {
        "type": "object",
        "required": ["event_id", "new_start_time"],
        "properties": {
            "event_id": _STR,
            "new_start_time": _STR,
            "new_end_time": _NULLABLE_STR,
        },
    },
    "add_calendar_event_participants": {
        "type": "object",
        "required": ["event_id", "participants"],
        "properties": {"event_id": _STR, "participants": _STR_ARRAY},
    },
    "append_to_file": {
        "type": "object",
        "required": ["file_id", "content"],
        "properties": {"file_id": _STR, "content": _STR},
    },
    "search_files_by_filename": {
        "type": "object",
        "required": ["filename"],
        "properties": {"filename": _STR},
    },
    "create_file": {
        "type": "object",
        "required": ["filename", "content"],
        "properties": {"filename": _STR, "content": _STR},
    },
    "delete_file": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": _STR},
    },
    "get_file_by_id": {
        "type": "object",
        "required": ["file_id"],
        "properties": {"file_id": _STR},
    },
    "list_files": {"type": "object", "properties": {}},
    "share_file": {
        "type": "object",
        "required": ["file_id", "email", "permission"],
        "properties": {
            "file_id": _STR,
            "email": _STR,
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
    },
    "search_files": {
        "type": "object",
        "required": ["query"],
        "properties": {"query": _STR},
    },
}


_DT_FORMATS = (
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        pass
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _lower(value: Any) -> str:
    return value.lower() if isinstance(value, str) else ""


def _json_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def _validate(value: Any, schema: dict[str, Any], root: dict[str, Any], path: str) -> list[str]:
    """Validate ``value`` against a small JSON-schema subset and return errors."""

    if not isinstance(schema, dict):
        return []

    if "$ref" in schema:
        ref = schema.get("$ref", "")
        if isinstance(ref, str) and ref.startswith("#/"):
            target: Any = root
            for part in ref[2:].split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                if not isinstance(target, dict) or part not in target:
                    return [f"{path}: unresolved schema reference"]
                target = target[part]
            if isinstance(target, dict):
                return _validate(value, target, root, path)
        return [f"{path}: unresolved schema reference"]

    if "anyOf" in schema:
        options = schema.get("anyOf") or []
        best: list[str] = []
        for option in options:
            if not isinstance(option, dict):
                continue
            errors = _validate(value, option, root, path)
            if not errors:
                return []
            if not best:
                best = errors
        return best or [f"{path}: value does not match any allowed type"]

    errors: list[str] = []
    expected_type = schema.get("type")

    if expected_type == "object":
        if not isinstance(value, dict):
            return [f"{path}: expected object"]
        for key in schema.get("required", []) or []:
            if key not in value:
                errors.append(f"{path}.{key}: missing required field")
        properties = schema.get("properties") or {}
        for key, child_schema in properties.items():
            if key in value and isinstance(child_schema, dict):
                errors.extend(_validate(value[key], child_schema, root, f"{path}.{key}"))
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}.{key}: unexpected field")
        return errors

    if expected_type == "array":
        if not isinstance(value, list):
            return [f"{path}: expected array"]
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                errors.extend(_validate(item, item_schema, root, f"{path}[{index}]"))
        return errors

    if expected_type == "string":
        if not isinstance(value, str):
            return [f"{path}: expected string"]
    elif expected_type == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return [f"{path}: expected integer"]
    elif expected_type == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return [f"{path}: expected number"]
    elif expected_type == "boolean":
        if not isinstance(value, bool):
            return [f"{path}: expected boolean"]
    elif expected_type == "null":
        if value is not None:
            return [f"{path}: expected null"]

    enum = schema.get("enum")
    if isinstance(enum, list) and value not in enum:
        errors.append(f"{path}: value must be one of {enum!r}")

    return errors


class Env:
    """Simulated office workspace."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self.pre_states_dir = pre_states_dir or os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        self._state: dict[str, Any] | None = None
        self._task_id: str | None = None
        self._reset_error: str | None = None
        self._next_ids = {"email": 0, "event": 0, "file": 0}

    # ------------------------------------------------------------------
    # Loading and state snapshots
    # ------------------------------------------------------------------

    def _locate_state_file(self, task_id: str) -> Path:
        base = Path(self.pre_states_dir).expanduser()
        if base.is_file():
            return base
        index_paths = [
            base.parent / "pre_state_index.json",
            base / "pre_state_index.json",
        ]
        entries: list[tuple[Path, str]] = []

        for index_path in index_paths:
            if not index_path.is_file():
                continue
            try:
                index = json.loads(index_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(index, dict) and isinstance(index.get(task_id), str):
                entries.append((index_path, index[task_id]))

        candidates: list[Path] = []
        for index_path, entry in entries:
            entry_path = Path(entry)
            if entry_path.is_absolute():
                candidates.append(entry_path)
            else:
                candidates.append(index_path.parent / entry_path)
                candidates.append(base / entry_path.name)
                candidates.append(base / entry_path)
        filename = TASK_TO_STATE_FILE.get(task_id, "state_000.json")
        candidates.extend(
            [
                base / filename,
                base / "state_000.json",
                base / "pre_states" / filename,
            ]
        )

        for candidate in candidates:
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(f"no pre-state file found for task {task_id!r}")

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {
            "inbox": {
                "account_email": "",
                "contact_list": [],
                "emails": {},
                "trash": {},
                "new_emails": [],
                "new_trash": [],
            },
            "calendar": {
                "account_email": "",
                "current_day": "2024-05-15",
                "events": {},
                "new_events": [],
            },
            "cloud_drive": {
                "account_email": "",
                "files": {},
                "new_files": [],
            },
        }

    @staticmethod
    def _normalise_shape(state: dict[str, Any]) -> None:
        empty = Env._empty_state()
        for section, defaults in empty.items():
            if not isinstance(state.get(section), dict):
                state[section] = copy.deepcopy(defaults)
            else:
                for key, default in defaults.items():
                    if key not in state[section]:
                        state[section][key] = copy.deepcopy(default)

        inbox = state["inbox"]
        if not isinstance(inbox.get("emails"), dict):
            inbox["emails"] = {}
        if not isinstance(inbox.get("trash"), dict):
            inbox["trash"] = {}
        if not isinstance(inbox.get("new_emails"), list):
            inbox["new_emails"] = []
        if not isinstance(inbox.get("new_trash"), list):
            inbox["new_trash"] = []
        if not isinstance(inbox.get("contact_list"), list):
            inbox["contact_list"] = []

        calendar = state["calendar"]
        if not isinstance(calendar.get("events"), dict):
            calendar["events"] = {}
        if not isinstance(calendar.get("new_events"), list):
            calendar["new_events"] = []

        drive = state["cloud_drive"]
        if not isinstance(drive.get("files"), dict):
            drive["files"] = {}
        if not isinstance(drive.get("new_files"), list):
            drive["new_files"] = []

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._reset_error = None
        try:
            path = self._locate_state_file(task_id)
            with path.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("pre-state is not a JSON object")
            self._normalise_shape(state)
            self._state = state

            email_ids = list(self._state["inbox"]["emails"].keys())
            email_ids += list(self._state["inbox"]["trash"].keys())
            email_ids += [
                email.get("id_")
                for email in self._state["inbox"]["new_emails"]
                if isinstance(email, dict)
            ]
            email_ids += [
                email.get("id_")
                for email in self._state["inbox"]["new_trash"]
                if isinstance(email, dict)
            ]
            event_ids = list(self._state["calendar"]["events"].keys())
            event_ids += [
                event.get("id_")
                for event in self._state["calendar"]["new_events"]
                if isinstance(event, dict)
            ]
            file_ids = list(self._state["cloud_drive"]["files"].keys())
            file_ids += [
                file.get("id_")
                for file in self._state["cloud_drive"]["new_files"]
                if isinstance(file, dict)
            ]
            self._next_ids = {
                "email": self._max_numeric_id(email_ids),
                "event": self._max_numeric_id(event_ids),
                "file": self._max_numeric_id(file_ids),
            }
        except Exception as exc:  # reset should remain inspectable instead of crashing
            self._reset_error = str(exc)
            self._state = self._empty_state()
            self._next_ids = {"email": 0, "event": 0, "file": 0}

    @staticmethod
    def _max_numeric_id(values: list[Any]) -> int:
        numbers = []
        for value in values:
            if isinstance(value, str) and value.isdigit():
                numbers.append(int(value))
        return max(numbers, default=0)

    def _new_id(self, kind: str) -> str:
        self._next_ids[kind] = self._next_ids.get(kind, 0) + 1
        return str(self._next_ids[kind])

    def _now(self) -> str:
        day = "2024-05-15"
        if self._state:
            candidate = self._state["calendar"].get("current_day")
            if isinstance(candidate, str) and candidate:
                day = candidate
        return f"{day}T00:00:00"

    # ------------------------------------------------------------------
    # Canonical state
    # ------------------------------------------------------------------

    @staticmethod
    def _strip_id(value: dict[str, Any]) -> dict[str, Any]:
        result = copy.deepcopy(value)
        result.pop("id_", None)
        return result

    def _canonical_attachment(
        self, attachment: Any, new_event_ids: set[str], new_files: dict[str, str]
    ) -> Any:
        if isinstance(attachment, list):
            return [
                self._canonical_attachment(item, new_event_ids, new_files)
                for item in attachment
            ]
        if not isinstance(attachment, dict):
            return copy.deepcopy(attachment)

        result = copy.deepcopy(attachment)
        atype = result.get("type")
        details = result.get("event_details")

        if isinstance(details, dict):
            details_id = details.get("id_")
            if isinstance(details_id, str) and details_id in new_event_ids:
                details["id_"] = "new"
            result["event_details"] = details

        if atype == "file":
            file_id = result.get("file_id")
            if isinstance(file_id, str) and file_id in new_files:
                result["new_file"] = new_files[file_id]
                result.pop("file_id", None)
            return result

        if atype == "event":
            if "event_details" not in result and "id_" in result:
                if str(result.get("id_")) in new_event_ids:
                    result["id_"] = "new"
            return result

        # Also accept a bare file/event object as an attachment.
        if "filename" in result and "content" in result:
            file_id = result.get("id_")
            filename = result.get("filename")
            if isinstance(file_id, str) and file_id in new_files:
                return {"new_file": filename}
            return result
        if "title" in result and "start_time" in result and "end_time" in result:
            if str(result.get("id_")) in new_event_ids:
                result["id_"] = "new"
            return result

        return result

    def state(self) -> dict[str, Any]:
        if self._state is None:
            return self._empty_state()

        result = copy.deepcopy(self._state)
        calendar = result["calendar"]
        drive = result["cloud_drive"]
        inbox = result["inbox"]

        new_event_ids = {
            str(event.get("id_"))
            for event in calendar.get("new_events", [])
            if isinstance(event, dict) and event.get("id_") is not None
        }
        new_files = {
            str(file.get("id_")): str(file.get("filename", ""))
            for file in drive.get("new_files", [])
            if isinstance(file, dict) and file.get("id_") is not None
        }

        def canon_email(email: Any, keep_id: bool) -> Any:
            if not isinstance(email, dict):
                return copy.deepcopy(email)
            item = copy.deepcopy(email)
            if "attachments" in item:
                item["attachments"] = self._canonical_attachment(
                    item["attachments"], new_event_ids, new_files
                )
            if not keep_id:
                item.pop("id_", None)
            return item

        inbox["emails"] = {
            key: canon_email(value, True)
            for key, value in inbox.get("emails", {}).items()
        }
        inbox["trash"] = {
            key: canon_email(value, True)
            for key, value in inbox.get("trash", {}).items()
        }
        inbox["new_emails"] = sorted(
            [
                canon_email(email, False)
                for email in inbox.get("new_emails", [])
                if isinstance(email, dict)
            ],
            key=_json_key,
        )
        inbox["new_trash"] = sorted(
            [
                canon_email(email, False)
                for email in inbox.get("new_trash", [])
                if isinstance(email, dict)
            ],
            key=_json_key,
        )

        new_events = []
        for event in calendar.get("new_events", []):
            if not isinstance(event, dict):
                continue
            item = copy.deepcopy(event)
            item["id_"] = "new"
            new_events.append(item)
        calendar["new_events"] = sorted(new_events, key=_json_key)

        drive["new_files"] = sorted(
            [
                self._strip_id(file)
                for file in drive.get("new_files", [])
                if isinstance(file, dict)
            ],
            key=_json_key,
        )

        return result

    # ------------------------------------------------------------------
    # Tool invocation
    # ------------------------------------------------------------------

    def call(self, tool: str, args: dict) -> dict[str, Any]:
        original_args = copy.deepcopy(args) if isinstance(args, (dict, list)) else args
        try:
            if self._state is None:
                return self._error(
                    tool,
                    original_args,
                    self._reset_error or "Environment is not reset.",
                )
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                return self._error(tool, original_args, f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                return self._error(tool, original_args, "Arguments must be a JSON object.")

            schema = TOOL_SCHEMAS[tool]
            errors = _validate(args, schema, schema, "arguments")
            if errors:
                return self._error(tool, original_args, "; ".join(errors))

            handler = getattr(self, f"_tool_{tool}", None)
            if handler is None:
                return self._error(tool, original_args, f"Invalid tool {tool} provided.")
            result = handler(args)
            json.dumps(result)
            return {
                "tool": tool,
                "args": original_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return self._error(tool, original_args, str(exc))
        except Exception as exc:  # never let a malformed call crash the environment
            return self._error(tool, original_args, f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _error(tool: Any, args: Any, message: str) -> dict[str, Any]:
        return {
            "tool": tool if isinstance(tool, str) else str(tool),
            "args": args,
            "ok": False,
            "result": "",
            "error": message,
        }

    # ------------------------------------------------------------------
    # Internal lookups
    # ------------------------------------------------------------------

    def _active_emails(self) -> list[tuple[str | None, dict[str, Any]]]:
        inbox = self._state["inbox"]  # type: ignore[index]
        items: list[tuple[str | None, dict[str, Any]]] = []
        for key, email in inbox.get("emails", {}).items():
            if isinstance(email, dict):
                items.append((str(key), email))
        for email in inbox.get("new_emails", []):
            if isinstance(email, dict):
                items.append((None, email))
        return items

    def _find_email(self, email_id: Any) -> dict[str, Any] | None:
        if not isinstance(email_id, str):
            return None
        for _key, email in self._active_emails():
            if str(email.get("id_")) == email_id:
                return email
        return None

    def _all_events(self) -> list[dict[str, Any]]:
        calendar = self._state["calendar"]  # type: ignore[index]
        events = [
            event
            for event in calendar.get("events", {}).values()
            if isinstance(event, dict)
        ]
        events.extend(
            event for event in calendar.get("new_events", []) if isinstance(event, dict)
        )
        return events

    def _find_event(self, event_id: Any) -> dict[str, Any] | None:
        if not isinstance(event_id, str):
            return None
        for event in self._all_events():
            if str(event.get("id_")) == event_id:
                return event
        return None

    def _all_files(self) -> list[dict[str, Any]]:
        drive = self._state["cloud_drive"]  # type: ignore[index]
        files = [
            file for file in drive.get("files", {}).values() if isinstance(file, dict)
        ]
        files.extend(
            file for file in drive.get("new_files", []) if isinstance(file, dict)
        )
        return files

    def _find_file(self, file_id: Any) -> dict[str, Any] | None:
        if isinstance(file_id, str):
            for file in self._all_files():
                if str(file.get("id_")) == file_id:
                    return file
        return None

    def _find_file_flexible(self, file_id: Any) -> dict[str, Any] | None:
        found = self._find_file(file_id)
        if found is not None:
            return found
        if isinstance(file_id, str):
            matches = [
                file
                for file in self._all_files()
                if _lower(file.get("filename")) == file_id.lower()
            ]
            if len(matches) == 1:
                return matches[0]
        return None

    def _remove_file(self, target: dict[str, Any]) -> dict[str, Any] | None:
        drive = self._state["cloud_drive"]  # type: ignore[index]
        for key, file in list(drive.get("files", {}).items()):
            if file is target:
                return drive["files"].pop(key)
        for index, file in enumerate(list(drive.get("new_files", []))):
            if file is target:
                return drive["new_files"].pop(index)
        return None

    @staticmethod
    def _sort_emails(emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            emails,
            key=lambda email: (
                str(email.get("timestamp", "")),
                str(email.get("id_", "")),
                _json_key(email),
            ),
        )

    @staticmethod
    def _sort_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            events,
            key=lambda event: (
                str(event.get("start_time", "")),
                str(event.get("id_", "")),
            ),
        )

    @staticmethod
    def _sort_files(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def key(file: dict[str, Any]) -> tuple[str, int, int, str]:
            raw_id = str(file.get("id_", ""))
            if raw_id.isdigit():
                id_group, id_value = 0, int(raw_id)
            else:
                id_group, id_value = 1, 0
            return (str(file.get("filename", "")), id_group, id_value, raw_id)

        return sorted(files, key=key)

    # ------------------------------------------------------------------
    # Email tools
    # ------------------------------------------------------------------

    def _create_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[Any] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
        status: str = "sent",
        read: bool = True,
    ) -> dict[str, Any]:
        inbox = self._state["inbox"]  # type: ignore[index]
        email = {
            "attachments": copy.deepcopy(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": self._new_id("email"),
            "read": read,
            "recipients": list(recipients),
            "sender": inbox.get("account_email", ""),
            "status": status,
            "subject": subject,
            "timestamp": self._now(),
        }
        inbox["new_emails"].append(email)
        return email

    def _notify_participants(self, participants: list[str], subject: str, body: str) -> None:
        if participants:
            self._create_email(list(dict.fromkeys(participants)), subject, body)

    def _tool_send_email(self, args: dict[str, Any]) -> dict[str, Any]:
        attachments = args.get("attachments")
        if attachments is None:
            attachments = []
        checked_attachments: list[dict[str, Any]] = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise ToolError("Each attachment must be an object.")
            item = copy.deepcopy(attachment)
            atype = item.get("type")
            if atype is None and "file_id" in item:
                atype = "file"
            if atype == "file":
                file_id = item.get("file_id")
                if not isinstance(file_id, str) or self._find_file(file_id) is None:
                    raise ToolError(f"Attachment file {file_id!r} not found.")
            elif atype == "event":
                details = item.get("event_details")
                if not isinstance(details, dict):
                    raise ToolError("Event attachments need an event_details object.")
                for field in ("title", "start_time", "end_time"):
                    if not isinstance(details.get(field), str):
                        raise ToolError(f"Event attachment is missing {field}.")
            else:
                raise ToolError("Attachment type must be 'file' or 'event'.")
            checked_attachments.append(item)

        email = self._create_email(
            recipients=args["recipients"],
            subject=args["subject"],
            body=args["body"],
            attachments=checked_attachments,
            cc=args.get("cc") or [],
            bcc=args.get("bcc") or [],
        )
        return copy.deepcopy(email)

    def _tool_delete_email(self, args: dict[str, Any]) -> dict[str, Any]:
        inbox = self._state["inbox"]  # type: ignore[index]
        email_id = args["email_id"]
        email = self._find_email(email_id)
        if email is None:
            raise ToolError(f"Email with id {email_id!r} not found.")

        for key, value in list(inbox.get("emails", {}).items()):
            if value is email:
                inbox["emails"].pop(key)
                inbox.setdefault("trash", {})[key] = email
                return copy.deepcopy(email)
        for index, value in enumerate(list(inbox.get("new_emails", []))):
            if value is email:
                inbox["new_emails"].pop(index)
                inbox.setdefault("new_trash", []).append(email)
                return copy.deepcopy(email)
        raise ToolError(f"Email with id {email_id!r} not found.")

    def _tool_get_unread_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        unread = [
            email for _key, email in self._active_emails() if not email.get("read", False)
        ]
        unread = self._sort_emails(unread)
        result = [copy.deepcopy(email) for email in unread]
        for email in unread:
            email["read"] = True
        return result

    def _tool_get_sent_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        emails = [
            email
            for _key, email in self._active_emails()
            if email.get("status") == "sent"
        ]
        return [copy.deepcopy(email) for email in self._sort_emails(emails)]

    def _tool_get_received_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        emails = [
            email
            for _key, email in self._active_emails()
            if email.get("status") == "received"
        ]
        return [copy.deepcopy(email) for email in self._sort_emails(emails)]

    def _tool_get_draft_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        emails = [
            email
            for _key, email in self._active_emails()
            if email.get("status") == "draft"
        ]
        return [copy.deepcopy(email) for email in self._sort_emails(emails)]

    def _tool_search_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("query"))
        sender = _lower(args.get("sender")) if args.get("sender") is not None else None
        matches = []
        for _key, email in self._active_emails():
            if sender is not None and _lower(email.get("sender")) != sender:
                continue
            haystack = f"{_lower(email.get('subject'))}\n{_lower(email.get('body'))}"
            if query and query not in haystack:
                continue
            matches.append(email)
        return [copy.deepcopy(email) for email in self._sort_emails(matches)]

    def _tool_search_contacts_by_name(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("query"))
        contacts = []
        for contact in self._state["inbox"].get("contact_list", []):  # type: ignore[index]
            if not isinstance(contact, dict):
                continue
            if query in _lower(contact.get("name")):
                contacts.append(copy.deepcopy(contact))
        return sorted(
            contacts,
            key=lambda item: (_lower(item.get("name")), _lower(item.get("email"))),
        )

    def _tool_search_contacts_by_email(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("query"))
        contacts = []
        for contact in self._state["inbox"].get("contact_list", []):  # type: ignore[index]
            if not isinstance(contact, dict):
                continue
            if query in _lower(contact.get("email")):
                contacts.append(copy.deepcopy(contact))
        return sorted(
            contacts,
            key=lambda item: (_lower(item.get("email")), _lower(item.get("name"))),
        )

    # ------------------------------------------------------------------
    # Calendar tools
    # ------------------------------------------------------------------

    def _tool_get_current_day(self, args: dict[str, Any]) -> str:
        return str(self._state["calendar"].get("current_day", ""))  # type: ignore[index]

    def _tool_search_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("query"))
        date = args.get("date")
        if date is not None:
            if not isinstance(date, str) or _parse_datetime(f"{date} 00:00") is None:
                raise ToolError("date must be in YYYY-MM-DD format.")

        matches = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            haystack = f"{_lower(event.get('title'))}\n{_lower(event.get('description'))}"
            if query and query not in haystack:
                continue
            if date is not None:
                start = _parse_datetime(event.get("start_time"))
                if start is None or start.strftime("%Y-%m-%d") != date:
                    continue
            matches.append(event)
        return [copy.deepcopy(event) for event in self._sort_events(matches)]

    def _tool_get_day_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        day = args["day"]
        if _parse_datetime(f"{day} 00:00") is None:
            raise ToolError("day must be in YYYY-MM-DD format.")
        matches = []
        for event in self._all_events():
            if event.get("status") == "canceled":
                continue
            start = _parse_datetime(event.get("start_time"))
            if start is not None and start.strftime("%Y-%m-%d") == day:
                matches.append(event)
        return [copy.deepcopy(event) for event in self._sort_events(matches)]

    def _tool_create_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        start = _parse_datetime(args.get("start_time"))
        end = _parse_datetime(args.get("end_time"))
        if start is None or end is None:
            raise ToolError("start_time and end_time must use YYYY-MM-DD HH:MM format.")
        if end <= start:
            raise ToolError("end_time must be after start_time.")

        owner = str(self._state["calendar"].get("account_email", ""))  # type: ignore[index]
        participants: list[str] = []
        for participant in [owner] + list(args.get("participants") or []):
            if not isinstance(participant, str):
                continue
            if participant.lower() not in {item.lower() for item in participants}:
                participants.append(participant)

        event = {
            "all_day": False,
            "description": args.get("description", "") or "",
            "end_time": _iso(end),
            "id_": self._new_id("event"),
            "location": args.get("location"),
            "participants": participants,
            "start_time": _iso(start),
            "status": "confirmed",
            "title": args["title"],
        }
        self._state["calendar"]["new_events"].append(event)  # type: ignore[index]
        body = (
            f"You have been invited to {event['title']}.\n"
            f"Start: {event['start_time']}\nEnd: {event['end_time']}\n"
            f"Location: {event['location'] or ''}\n{event['description']}"
        )
        self._notify_participants(participants, f"Invitation: {event['title']}", body)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event = self._find_event(args["event_id"])
        if event is None:
            raise ToolError(f"Event with id {args['event_id']!r} not found.")
        already_canceled = event.get("status") == "canceled"
        event["status"] = "canceled"
        if not already_canceled:
            body = f"The event {event.get('title')} has been canceled."
            self._notify_participants(
                [
                    str(item)
                    for item in event.get("participants", [])
                    if isinstance(item, str)
                ],
                f"Canceled: {event.get('title')}",
                body,
            )
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event = self._find_event(args["event_id"])
        if event is None:
            raise ToolError(f"Event with id {args['event_id']!r} not found.")
        start = _parse_datetime(args.get("new_start_time"))
        if start is None:
            raise ToolError("new_start_time must use YYYY-MM-DD HH:MM format.")
        if args.get("new_end_time") is None:
            old_start = _parse_datetime(event.get("start_time"))
            old_end = _parse_datetime(event.get("end_time"))
            if old_start is None or old_end is None:
                raise ToolError("Existing event has invalid times.")
            end = start + (old_end - old_start)
        else:
            end = _parse_datetime(args.get("new_end_time"))
            if end is None:
                raise ToolError("new_end_time must use YYYY-MM-DD HH:MM format.")
        if end <= start:
            raise ToolError("new_end_time must be after new_start_time.")

        event["start_time"] = _iso(start)
        event["end_time"] = _iso(end)
        body = (
            f"The event {event.get('title')} has been rescheduled.\n"
            f"New start: {event['start_time']}\nNew end: {event['end_time']}"
        )
        self._notify_participants(
            [
                str(item)
                for item in event.get("participants", [])
                if isinstance(item, str)
            ],
            f"Rescheduled: {event.get('title')}",
            body,
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args: dict[str, Any]) -> dict[str, Any]:
        event = self._find_event(args["event_id"])
        if event is None:
            raise ToolError(f"Event with id {args['event_id']!r} not found.")
        existing = {
            _lower(item)
            for item in event.get("participants", [])
            if isinstance(item, str)
        }
        added: list[str] = []
        for participant in args["participants"]:
            if participant.lower() not in existing:
                event.setdefault("participants", []).append(participant)
                existing.add(participant.lower())
                added.append(participant)
        if added:
            body = f"You have been added to the event {event.get('title')}."
            self._notify_participants(added, f"Added to event: {event.get('title')}", body)
        return copy.deepcopy(event)

    # ------------------------------------------------------------------
    # Cloud-drive tools
    # ------------------------------------------------------------------

    def _tool_append_to_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._find_file_flexible(args["file_id"])
        if file is None:
            raise ToolError(f"File with id {args['file_id']!r} not found.")
        file["content"] = str(file.get("content", "")) + args["content"]
        file["size"] = len(file["content"])
        file["last_modified"] = self._now()
        return copy.deepcopy(file)

    def _tool_search_files_by_filename(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("filename"))
        matches = [
            file
            for file in self._all_files()
            if query in _lower(file.get("filename"))
        ]
        return [copy.deepcopy(file) for file in self._sort_files(matches)]

    def _tool_create_file(self, args: dict[str, Any]) -> dict[str, Any]:
        drive = self._state["cloud_drive"]  # type: ignore[index]
        file = {
            "content": args["content"],
            "filename": args["filename"],
            "id_": self._new_id("file"),
            "last_modified": self._now(),
            "owner": drive.get("account_email", ""),
            "shared_with": {},
            "size": len(args["content"]),
        }
        drive["new_files"].append(file)
        return copy.deepcopy(file)

    def _tool_delete_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._find_file_flexible(args["file_id"])
        if file is None:
            raise ToolError(f"File with id {args['file_id']!r} not found.")
        removed = self._remove_file(file)
        if removed is None:
            raise ToolError(f"File with id {args['file_id']!r} not found.")
        return copy.deepcopy(removed)

    def _tool_get_file_by_id(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._find_file(args["file_id"])
        if file is None:
            raise ToolError(f"File with id {args['file_id']!r} not found.")
        return copy.deepcopy(file)

    def _tool_list_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return [copy.deepcopy(file) for file in self._sort_files(self._all_files())]

    def _tool_share_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file = self._find_file_flexible(args["file_id"])
        if file is None:
            raise ToolError(f"File with id {args['file_id']!r} not found.")
        file.setdefault("shared_with", {})[args["email"]] = args["permission"]
        return copy.deepcopy(file)

    def _tool_search_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = _lower(args.get("query"))
        matches = [
            file for file in self._all_files() if query in _lower(file.get("content"))
        ]
        return [copy.deepcopy(file) for file in self._sort_files(matches)]


__all__ = ["Env", "TOOL_SCHEMAS"]
