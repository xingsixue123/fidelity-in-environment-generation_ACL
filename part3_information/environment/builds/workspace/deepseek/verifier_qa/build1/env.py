"""Deterministic simulator for the Blue Sparrow Tech office workspace.

The simulator loads the seed snapshot for a task, exposes the 24 tools from
``tools.json`` and returns a canonical JSON snapshot from :meth:`Env.state`.
"""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# The tool contract.  Only property types required/used by tools.json are
# represented; additional properties are allowed by the published schemas.
_TYPES = {
    "str": lambda v: isinstance(v, str),
    "str_list": lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v),
    "obj_list": lambda v: isinstance(v, list) and all(isinstance(x, dict) for x in v),
    "nullable_str": lambda v: v is None or isinstance(v, str),
    "nullable_str_list": lambda v: v is None
    or (isinstance(v, list) and all(isinstance(x, str) for x in v)),
    "nullable_obj_list": lambda v: v is None
    or (isinstance(v, list) and all(isinstance(x, dict) for x in v)),
    "permission": lambda v: v in ("r", "rw"),
}

_TOOLS: dict[str, dict[str, Any]] = {
    "send_email": {
        "required": ["recipients", "subject", "body"],
        "properties": {
            "recipients": "str_list",
            "subject": "str",
            "body": "str",
            "attachments": "nullable_obj_list",
            "cc": "nullable_str_list",
            "bcc": "nullable_str_list",
        },
    },
    "delete_email": {"required": ["email_id"], "properties": {"email_id": "str"}},
    "get_unread_emails": {"required": [], "properties": {}},
    "get_sent_emails": {"required": [], "properties": {}},
    "get_received_emails": {"required": [], "properties": {}},
    "get_draft_emails": {"required": [], "properties": {}},
    "search_emails": {
        "required": ["query"],
        "properties": {"query": "str", "sender": "nullable_str"},
    },
    "search_contacts_by_name": {
        "required": ["query"],
        "properties": {"query": "str"},
    },
    "search_contacts_by_email": {
        "required": ["query"],
        "properties": {"query": "str"},
    },
    "get_current_day": {"required": [], "properties": {}},
    "search_calendar_events": {
        "required": ["query"],
        "properties": {"query": "str", "date": "nullable_str"},
    },
    "get_day_calendar_events": {"required": ["day"], "properties": {"day": "str"}},
    "create_calendar_event": {
        "required": ["title", "start_time", "end_time"],
        "properties": {
            "title": "str",
            "start_time": "str",
            "end_time": "str",
            "description": "str",
            "participants": "nullable_str_list",
            "location": "nullable_str",
        },
    },
    "cancel_calendar_event": {
        "required": ["event_id"],
        "properties": {"event_id": "str"},
    },
    "reschedule_calendar_event": {
        "required": ["event_id", "new_start_time"],
        "properties": {
            "event_id": "str",
            "new_start_time": "str",
            "new_end_time": "nullable_str",
        },
    },
    "add_calendar_event_participants": {
        "required": ["event_id", "participants"],
        "properties": {"event_id": "str", "participants": "str_list"},
    },
    "append_to_file": {
        "required": ["file_id", "content"],
        "properties": {"file_id": "str", "content": "str"},
    },
    "search_files_by_filename": {
        "required": ["filename"],
        "properties": {"filename": "str"},
    },
    "create_file": {
        "required": ["filename", "content"],
        "properties": {"filename": "str", "content": "str"},
    },
    "delete_file": {"required": ["file_id"], "properties": {"file_id": "str"}},
    "get_file_by_id": {"required": ["file_id"], "properties": {"file_id": "str"}},
    "list_files": {"required": [], "properties": {}},
    "share_file": {
        "required": ["file_id", "email", "permission"],
        "properties": {
            "file_id": "str",
            "email": "str",
            "permission": "permission",
        },
    },
    "search_files": {"required": ["query"], "properties": {"query": "str"}},
}


class _ToolError(Exception):
    """An expected tool error (bad call or missing data)."""


def _json_copy(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False))


def _canonical_sort_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _numeric_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1


def _parse_iso_datetime(value: str) -> datetime:
    """Parse the accepted event time representations."""
    if not isinstance(value, str):
        raise _ToolError("Time must be a string.")
    text = value.strip()
    for fmt in (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text)
        # Require a date and a time component in the input.
        if "T" in text or " " in text:
            return parsed.replace(tzinfo=None)
    except ValueError:
        pass
    raise _ToolError(
        "Invalid datetime format; expected 'YYYY-MM-DD HH:MM'."
    )


def _format_iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _format_space(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def _parse_date(value: str) -> str:
    if not isinstance(value, str):
        raise _ToolError("Date must be a string.")
    try:
        parsed = datetime.strptime(value.strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise _ToolError("Invalid date format; expected 'YYYY-MM-DD'.") from exc
    return parsed.strftime("%Y-%m-%d")


def _address_from_display(value: str) -> str:
    """Extract the address from 'Name <addr>', otherwise strip whitespace.

    This display-name parsing is used only by send_email and
    create_calendar_event (as specified for the environment).  Tools whose
    contract says emails are stored raw (add participants / share_file) do not
    call this helper.
    """
    text = value.strip()
    match = re.match(r"^.*<\s*([^<>]+?)\s*>\s*$", text)
    if match:
        return match.group(1).strip()
    return text


class Env:
    def __init__(self) -> None:
        self._pre_states_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        self._task_id: str | None = None
        self._calendar: dict[str, Any] = {}
        self._files: dict[str, Any] = {}
        self._new_files: list[dict[str, Any]] = []
        self._trash: dict[str, Any] = {}
        self._new_trash: list[dict[str, Any]] = []
        self._next_event_id = 1
        self._next_file_id = 1
        self._next_email_id = 1
        self._created_file_names: dict[str, str] = {}
        self._clock = "2024-05-15T00:00:00"
        self.reset("UT0")

    # ------------------------------------------------------------------ loading
    def _find_pre_state(self, task_id: str) -> Path:
        directory = self._pre_states_dir
        index_candidates = [
            directory.parent / "pre_state_index.json",
            directory / "pre_state_index.json",
        ]
        for index_path in index_candidates:
            if index_path.is_file():
                try:
                    mapping = json.loads(index_path.read_text(encoding="utf-8"))
                except Exception:
                    mapping = {}
                rel = mapping.get(task_id)
                if isinstance(rel, str):
                    candidates = [
                        index_path.parent / rel,
                        directory / rel,
                        directory / Path(rel).name,
                    ]
                    for candidate in candidates:
                        if candidate.is_file():
                            return candidate
        fallback = directory / "state_000.json"
        if fallback.is_file():
            return fallback
        raise FileNotFoundError(f"Could not find pre-state for task {task_id!r}")

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        path = self._find_pre_state(task_id)
        raw = json.loads(path.read_text(encoding="utf-8"))

        calendar = raw.get("calendar", {})
        cloud = raw.get("cloud_drive", {})
        inbox = raw.get("inbox", {})

        self._calendar = {
            "account_email": calendar.get(
                "account_email", "emma.johnson@bluesparrowtech.com"
            ),
            "current_day": calendar.get("current_day", "2024-05-15"),
            "events": copy.deepcopy(calendar.get("events", {})),
        }
        # Any pre-existing new_* entries are folded into the runtime structures
        # (the seed snapshots have empty lists, but this keeps reset general).
        self._new_events: list[dict[str, Any]] = []
        used_event_ids = set(str(k) for k in calendar.get("events", {}).keys())
        next_event_candidate = self._next_numeric_id(list(used_event_ids))
        for item in copy.deepcopy(calendar.get("new_events", [])):
            event = dict(item)
            runtime_id = str(event.get("id_") or "")
            if runtime_id in ("", "new") or runtime_id in used_event_ids:
                while str(next_event_candidate) in used_event_ids:
                    next_event_candidate += 1
                runtime_id = str(next_event_candidate)
                next_event_candidate += 1
            used_event_ids.add(runtime_id)
            event["id_"] = runtime_id
            self._new_events.append(event)

        self._cloud_account_email = cloud.get(
            "account_email", self._calendar["account_email"]
        )
        self._files = copy.deepcopy(cloud.get("files", {}))
        self._new_files = []
        used_file_ids = set(str(k) for k in cloud.get("files", {}).keys())
        next_file_candidate = self._next_numeric_id(list(used_file_ids))
        for item in copy.deepcopy(cloud.get("new_files", [])):
            file_obj = dict(item)
            runtime_id = str(file_obj.get("id_") or "")
            if runtime_id == "" or runtime_id in used_file_ids:
                while str(next_file_candidate) in used_file_ids:
                    next_file_candidate += 1
                runtime_id = str(next_file_candidate)
                next_file_candidate += 1
            used_file_ids.add(runtime_id)
            file_obj["id_"] = runtime_id
            self._new_files.append(file_obj)
            self._created_file_names[runtime_id] = file_obj.get("filename", "")

        self._inbox_account_email = inbox.get(
            "account_email", self._calendar["account_email"]
        )
        self._contact_list = copy.deepcopy(inbox.get("contact_list", []))
        self._emails = copy.deepcopy(inbox.get("emails", {}))
        self._trash = copy.deepcopy(inbox.get("trash", {}))
        self._new_emails: list[dict[str, Any]] = []
        for item in copy.deepcopy(inbox.get("new_emails", [])):
            email = dict(item)
            email["id_"] = str(email.get("id_") or "")
            if not email["id_"]:
                email["id_"] = self._allocate_id(self._emails)
            self._new_emails.append(email)
        self._new_trash = []
        for item in copy.deepcopy(inbox.get("new_trash", [])):
            email = dict(item)
            email["id_"] = str(email.get("id_") or "")
            if not email["id_"]:
                email["id_"] = self._allocate_id(self._emails)
            self._new_trash.append(email)

        self._created_file_names: dict[str, str] = {
            str(file_obj["id_"]): file_obj.get("filename", "")
            for file_obj in self._new_files
        }

        self._next_event_id = self._next_numeric_id(
            list(self._calendar["events"].keys())
            + [e.get("id_", "") for e in self._new_events]
        )
        self._next_file_id = self._next_numeric_id(
            list(self._files.keys()) + [f.get("id_", "") for f in self._new_files]
        )
        self._next_email_id = self._next_numeric_id(
            list(self._emails.keys())
            + list(self._trash.keys())
            + [e.get("id_", "") for e in self._new_emails]
            + [e.get("id_", "") for e in self._new_trash]
        )
        current_day = self._calendar.get("current_day", "2024-05-15")
        if not isinstance(current_day, str):
            current_day = "2024-05-15"
        self._clock = f"{current_day}T00:00:00"

    def _allocate_id(self, mapping: dict[str, Any]) -> str:
        return str(self._next_numeric_id(list(mapping.keys())))

    def _next_numeric_id(self, values: list[Any]) -> int:
        maximum = 0
        for value in values:
            try:
                maximum = max(maximum, int(str(value)))
            except (TypeError, ValueError):
                continue
        return maximum + 1

    # ------------------------------------------------------------- state output
    def _resolve_event_ref(
        self, event_ref: dict[str, Any], placeholder: bool
    ) -> dict[str, Any]:
        runtime_id = str(event_ref.get("__event_ref__", ""))
        event = self._find_event(runtime_id)
        if event is not None:
            out = copy.deepcopy(event)
            if self._event_is_new(runtime_id) and placeholder:
                out["id_"] = "new"
            return out
        snapshot = copy.deepcopy(event_ref.get("__event_snapshot__", {}))
        if snapshot:
            if self._event_is_new(str(snapshot.get("id_", ""))) and placeholder:
                snapshot["id_"] = "new"
            return snapshot
        return {}

    def _serialize_attachment(self, attachment: Any, placeholder: bool) -> Any:
        if isinstance(attachment, dict):
            if "__event_ref__" in attachment:
                return self._resolve_event_ref(attachment, placeholder)
            if "new_file" in attachment:
                return copy.deepcopy(attachment)
            out = copy.deepcopy(attachment)
            if placeholder:
                runtime_id = str(out.get("id_", ""))
                if runtime_id and self._event_is_new(runtime_id):
                    out["id_"] = "new"
            return out
        return copy.deepcopy(attachment)

    def _serialize_email(self, email: dict[str, Any], placeholder: bool) -> dict[str, Any]:
        out = copy.deepcopy(email)
        out["attachments"] = [
            self._serialize_attachment(att, placeholder)
            for att in out.get("attachments", [])
        ]
        if placeholder:
            out.pop("id_", None)
        return out

    def _serialize_event(self, event: dict[str, Any], placeholder: bool) -> dict[str, Any]:
        out = copy.deepcopy(event)
        if placeholder and self._event_is_new(str(out.get("id_", ""))):
            out["id_"] = "new"
        return out

    def _serialize_file(self, file_obj: dict[str, Any], placeholder: bool) -> dict[str, Any]:
        out = copy.deepcopy(file_obj)
        if placeholder:
            out.pop("id_", None)
        return out

    def _event_is_new(self, runtime_id: str) -> bool:
        return any(str(event.get("id_", "")) == str(runtime_id) for event in self._new_events)

    def _sorted_new(self, items: list[Any]) -> list[Any]:
        return sorted(items, key=_canonical_sort_key)

    def state(self) -> dict[str, Any]:
        calendar = {
            "account_email": self._calendar["account_email"],
            "current_day": self._calendar["current_day"],
            "events": _json_copy(self._calendar["events"]),
            "new_events": self._sorted_new(
                [self._serialize_event(event, True) for event in self._new_events]
            ),
        }
        cloud_drive = {
            "account_email": getattr(
                self, "_cloud_account_email", self._calendar.get("account_email")
            ),
            "files": _json_copy(self._files),
            "new_files": self._sorted_new(
                [self._serialize_file(file_obj, True) for file_obj in self._new_files]
            ),
        }
        new_emails = [
            self._serialize_email(email, True) for email in self._new_emails
        ]
        new_trash = [
            self._serialize_email(email, True) for email in self._new_trash
        ]
        inbox = {
            "account_email": self._inbox_account_email,
            "contact_list": _json_copy(self._contact_list),
            "emails": _json_copy(self._emails),
            "new_emails": self._sorted_new(new_emails),
            "new_trash": self._sorted_new(new_trash),
            "trash": _json_copy(self._trash),
        }
        state_obj = {
            "calendar": calendar,
            "cloud_drive": cloud_drive,
            "inbox": inbox,
        }
        # Canonicalise key ordering (all keys in the seed snapshots are sorted).
        return json.loads(json.dumps(state_obj, sort_keys=True, ensure_ascii=False))

    # The inbox fields are kept on the instance after reset.
    @property
    def _inbox_account_email(self) -> str:
        return getattr(self, "_inbox_account_email_value", "emma.johnson@bluesparrowtech.com")

    @_inbox_account_email.setter
    def _inbox_account_email(self, value: str) -> None:
        self._inbox_account_email_value = value

    @property
    def _contact_list(self) -> list[dict[str, Any]]:
        return getattr(self, "_contact_list_value", [])

    @_contact_list.setter
    def _contact_list(self, value: list[dict[str, Any]]) -> None:
        self._contact_list_value = value

    # --------------------------------------------------------------- helpers
    def _find_seed_event(self, event_id: str) -> dict[str, Any] | None:
        return self._calendar["events"].get(str(event_id))

    def _find_new_event(self, event_id: str) -> dict[str, Any] | None:
        for event in self._new_events:
            if str(event.get("id_", "")) == str(event_id):
                return event
        return None

    def _find_event(self, event_id: str) -> dict[str, Any] | None:
        return self._find_seed_event(event_id) or self._find_new_event(event_id)

    def _find_seed_file(self, file_id: str) -> dict[str, Any] | None:
        return self._files.get(str(file_id))

    def _find_new_file(self, file_id: str) -> dict[str, Any] | None:
        for file_obj in self._new_files:
            if str(file_obj.get("id_", "")) == str(file_id):
                return file_obj
        return None

    def _find_file(self, file_id: str) -> dict[str, Any] | None:
        return self._find_seed_file(file_id) or self._find_new_file(file_id)

    def _find_file_by_filename(self, filename: str) -> dict[str, Any] | None:
        for file_obj in list(self._files.values()) + self._new_files:
            if file_obj.get("filename") == filename:
                return file_obj
        for file_obj in list(self._files.values()) + self._new_files:
            if str(file_obj.get("filename", "")).lower() == str(filename).lower():
                return file_obj
        return None

    def _all_events(self) -> list[tuple[str, dict[str, Any]]]:
        result: list[tuple[str, dict[str, Any]]] = []
        for key, event in self._calendar["events"].items():
            result.append((str(key), event))
        for event in self._new_events:
            result.append((str(event.get("id_", "")), event))
        return result

    def _event_on_day(self, event: dict[str, Any], day: str) -> bool:
        start = str(event.get("start_time", ""))
        end = str(event.get("end_time", ""))
        start_day = start[:10]
        end_day = end[:10]
        return bool(start_day) and start_day <= day <= (end_day or start_day)

    def _all_files(self) -> list[dict[str, Any]]:
        return list(self._files.values()) + list(self._new_files)

    def _all_active_emails(self) -> list[tuple[str, dict[str, Any]]]:
        result: list[tuple[str, dict[str, Any]]] = [
            (str(key), email) for key, email in self._emails.items()
        ]
        result.extend(
            (str(email.get("id_", "")), email) for email in self._new_emails
        )
        return sorted(result, key=lambda item: (_numeric_id(item[0]), item[0]))

    def _new_email_id(self) -> str:
        value = str(self._next_email_id)
        self._next_email_id += 1
        return value

    def _new_event_id(self) -> str:
        value = str(self._next_event_id)
        self._next_event_id += 1
        return value

    def _new_file_id(self) -> str:
        value = str(self._next_file_id)
        self._next_file_id += 1
        return value

    def _add_new_email(self, email: dict[str, Any]) -> None:
        self._new_emails.append(email)

    def _send_internal_email(
        self,
        recipients: list[str],
        subject: str,
        body: str,
        attachments: list[Any] | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict[str, Any]:
        email = {
            "attachments": copy.deepcopy(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": self._new_email_id(),
            "read": True,
            "recipients": list(recipients),
            "sender": self._inbox_account_email,
            "status": "sent",
            "subject": subject,
            "timestamp": self._clock,
        }
        self._add_new_email(email)
        return email

    @staticmethod
    def _valid_address_value(value: str) -> bool:
        # Deliberately permissive: the published schema only constrains these
        # fields to strings; the workspace accepts addresses as given.
        return isinstance(value, str)

    def _check_schema(self, tool: str, args: dict[str, Any]) -> None:
        spec = _TOOLS[tool]
        for key in spec["required"]:
            if key not in args:
                raise _ToolError(f"Missing required parameter '{key}'.")
        for key, value in args.items():
            type_name = spec["properties"].get(key)
            if type_name is None:
                continue  # additional properties are allowed
            validator = _TYPES[type_name]
            if not validator(value):
                raise _ToolError(
                    f"Invalid argument '{key}': expected {type_name.replace('_', ' ')}."
                )

    # ------------------------------------------------------------- tool entry
    @staticmethod
    def _safe_echo(value: Any) -> Any:
        try:
            return json.loads(json.dumps(value, ensure_ascii=False))
        except Exception:
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            try:
                return str(value)
            except Exception:
                return "<unserialisable>"

    def call(self, tool: str, args: dict) -> dict:
        raw_args = self._safe_echo(args)
        echoed_tool = self._safe_echo(tool)
        try:
            if not isinstance(tool, str) or tool not in _TOOLS:
                return {
                    "tool": echoed_tool,
                    "args": raw_args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            if not isinstance(args, dict):
                return {
                    "tool": tool,
                    "args": raw_args,
                    "ok": False,
                    "result": "",
                    "error": "Arguments must be a JSON object.",
                }
            self._check_schema(tool, args)
            result = self._dispatch(tool, args)
            # Ensure the result is pure JSON data and not sharing internal refs.
            result = json.loads(json.dumps(result, ensure_ascii=False))
            return {
                "tool": tool,
                "args": raw_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except _ToolError as exc:
            return {
                "tool": echoed_tool,
                "args": raw_args,
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:  # never let a malformed call crash the episode
            return {
                "tool": echoed_tool,
                "args": raw_args,
                "ok": False,
                "result": "",
                "error": f"Tool execution failed: {exc}",
            }

    def _dispatch(self, tool: str, args: dict[str, Any]) -> Any:
        method = getattr(self, f"_tool_{tool}")
        return method(args)

    # ------------------------------------------------------------ mail tools
    def _tool_get_unread_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for _, email in self._all_active_emails():
            if not email.get("read", True):
                email["read"] = True
                result.append(self._serialize_email(email, False))
        return result

    def _tool_get_sent_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            self._serialize_email(email, False)
            for _, email in self._all_active_emails()
            if email.get("status") == "sent"
        ]

    def _tool_get_received_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            self._serialize_email(email, False)
            for _, email in self._all_active_emails()
            if email.get("status") == "received"
        ]

    def _tool_get_draft_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            self._serialize_email(email, False)
            for _, email in self._all_active_emails()
            if email.get("status") == "draft"
        ]

    def _tool_search_emails(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].lower()
        sender_filter = args.get("sender")
        if sender_filter is not None:
            sender_filter = _address_from_display(sender_filter).lower()
        matches: list[dict[str, Any]] = []
        for _, email in self._all_active_emails():
            if sender_filter is not None:
                if str(email.get("sender", "")).lower() != sender_filter:
                    continue
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query in subject or query in body:
                matches.append(self._serialize_email(email, False))
        return matches

    def _tool_send_email(self, args: dict[str, Any]) -> dict[str, Any]:
        recipients = [
            _address_from_display(addr) for addr in args["recipients"]
        ]
        cc = [
            _address_from_display(addr) for addr in (args.get("cc") or [])
        ]
        bcc = [
            _address_from_display(addr) for addr in (args.get("bcc") or [])
        ]
        raw_attachments = args.get("attachments") or []
        resolved_attachments: list[Any] = []
        for attachment in raw_attachments:
            if not isinstance(attachment, dict):
                raise _ToolError("Each attachment must be an object.")
            att_type = attachment.get("type")
            if att_type == "file":
                file_id = attachment.get("file_id")
                if file_id is None:
                    raise _ToolError("A file attachment must include 'file_id'.")
                file_id = str(file_id)
                file_obj = self._find_file(file_id)
                if file_obj is None:
                    raise _ToolError(f"File with id {file_id} not found.")
                if self._find_new_file(file_id) is not None:
                    resolved_attachments.append(
                        {"new_file": file_obj.get("filename", "")}
                    )
                else:
                    resolved_attachments.append(file_id)
            elif att_type == "event":
                event_details = attachment.get("event_details")
                if not isinstance(event_details, dict):
                    raise _ToolError(
                        "An event attachment must include an 'event_details' object."
                    )
                runtime_id = str(event_details.get("id_", ""))
                if runtime_id and self._find_event(runtime_id) is not None:
                    resolved_attachments.append({"__event_ref__": runtime_id})
                else:
                    snapshot = copy.deepcopy(event_details)
                    snapshot.setdefault("all_day", False)
                    snapshot.setdefault("status", "confirmed")
                    snapshot.setdefault("location", None)
                    snapshot.setdefault("participants", [])
                    resolved_attachments.append(
                        {
                            "__event_ref__": "",
                            "__event_snapshot__": snapshot,
                        }
                    )
            else:
                raise _ToolError(
                    "Attachment 'type' must be either 'file' or 'event'."
                )

        email = self._send_internal_email(
            recipients=recipients,
            subject=args["subject"],
            body=args["body"],
            attachments=resolved_attachments,
            cc=cc,
            bcc=bcc,
        )
        return self._serialize_email(email, False)

    def _tool_delete_email(self, args: dict[str, Any]) -> dict[str, Any]:
        email_id = str(args["email_id"])
        if email_id in self._emails:
            email = self._emails.pop(email_id)
            self._trash[email_id] = email
            return self._serialize_email(email, False)
        for index, email in enumerate(self._new_emails):
            if str(email.get("id_", "")) == email_id:
                removed = self._new_emails.pop(index)
                self._new_trash.append(removed)
                return self._serialize_email(removed, False)
        raise _ToolError(f"Email with id {email_id} not found.")

    def _tool_search_contacts_by_name(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contact_list
            if query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contact_list
            if query in str(contact.get("email", "")).lower()
        ]

    # -------------------------------------------------------- calendar tools
    def _tool_get_current_day(self, args: dict[str, Any]) -> str:
        return self._calendar["current_day"]

    def _tool_search_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].lower()
        date_filter = args.get("date")
        if date_filter is not None:
            date_filter = _parse_date(date_filter)
        matches: list[dict[str, Any]] = []
        for runtime_id, event in self._all_events():
            if event.get("status") == "canceled":
                continue
            if date_filter is not None and not self._event_on_day(event, date_filter):
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query in title or query in description:
                matches.append(self._serialize_event(event, False))
        matches.sort(
            key=lambda ev: (str(ev.get("start_time", "")), _numeric_id(str(ev.get("id_", ""))))
        )
        return matches

    def _tool_get_day_calendar_events(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        day = _parse_date(args["day"])
        matches: list[dict[str, Any]] = []
        for _, event in self._all_events():
            if event.get("status") == "canceled":
                continue
            if self._event_on_day(event, day):
                matches.append(self._serialize_event(event, False))
        matches.sort(
            key=lambda ev: (str(ev.get("start_time", "")), _numeric_id(str(ev.get("id_", ""))))
        )
        return matches

    def _tool_create_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        start_dt = _parse_iso_datetime(args["start_time"])
        end_dt = _parse_iso_datetime(args["end_time"])
        if end_dt < start_dt:
            raise _ToolError("Event end_time cannot be before start_time.")

        raw_participants = args.get("participants")
        if raw_participants is None:
            participants: list[str] = []
        else:
            participants = [
                _address_from_display(addr) for addr in raw_participants
            ]
        owner = self._calendar["account_email"]
        if not any(p.lower() == owner.lower() for p in participants):
            participants.append(owner)

        event_id = self._new_event_id()
        event = {
            "all_day": False,
            "description": args.get("description", ""),
            "end_time": _format_iso(end_dt),
            "id_": event_id,
            "location": args.get("location"),
            "participants": participants,
            "start_time": _format_iso(start_dt),
            "status": "confirmed",
            "title": args["title"],
        }
        self._new_events.append(event)

        invitation = self._send_internal_email(
            recipients=list(participants),
            subject=f"Invitation: {event['title']}",
            body=event["description"],
            attachments=[{"__event_ref__": event_id}],
        )
        # The invitation is generated as part of the event operation.
        _ = invitation
        return self._serialize_event(event, False)

    def _tool_cancel_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event_id = str(args["event_id"])
        event = self._find_event(event_id)
        if event is None:
            raise _ToolError(f"Event with id {event_id} not found.")
        event["status"] = "canceled"
        self._send_internal_email(
            recipients=list(event.get("participants", [])),
            subject=f"Canceled: {event.get('title', '')}",
            body=f"The event '{event.get('title', '')}' has been canceled.",
        )
        return self._serialize_event(event, False)

    def _tool_reschedule_calendar_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event_id = str(args["event_id"])
        event = self._find_event(event_id)
        if event is None:
            raise _ToolError(f"Event with id {event_id} not found.")
        new_start_dt = _parse_iso_datetime(args["new_start_time"])
        new_end_raw = args.get("new_end_time")
        if new_end_raw is None:
            old_start = _parse_iso_datetime(str(event.get("start_time", "")))
            old_end = _parse_iso_datetime(str(event.get("end_time", "")))
            duration = old_end - old_start
            new_end_dt = new_start_dt + duration
        else:
            new_end_dt = _parse_iso_datetime(new_end_raw)
        if new_end_dt < new_start_dt:
            raise _ToolError("Event end_time cannot be before start_time.")

        event["start_time"] = _format_iso(new_start_dt)
        event["end_time"] = _format_iso(new_end_dt)
        self._send_internal_email(
            recipients=list(event.get("participants", [])),
            subject=f"Rescheduled: {event.get('title', '')}",
            body=(
                f"The event '{event.get('title', '')}' has been rescheduled to "
                f"{_format_space(new_start_dt)} - {_format_space(new_end_dt)}."
            ),
        )
        return self._serialize_event(event, False)

    def _tool_add_calendar_event_participants(self, args: dict[str, Any]) -> dict[str, Any]:
        event_id = str(args["event_id"])
        event = self._find_event(event_id)
        if event is None:
            raise _ToolError(f"Event with id {event_id} not found.")
        # Per the environment contract, add_calendar_event_participants stores
        # the raw address strings (it does not parse display-name addresses).
        new_participants = list(args["participants"])
        for participant in new_participants:
            event.setdefault("participants", []).append(participant)
        if new_participants:
            self._send_internal_email(
                recipients=new_participants,
                subject=f"Invitation: {event.get('title', '')}",
                body=event.get("description", ""),
                attachments=[{"__event_ref__": event_id}],
            )
        return self._serialize_event(event, False)

    # ------------------------------------------------------------ drive tools
    def _file_result(self, file_obj: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(file_obj)

    def _tool_list_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        files = self._all_files()
        files.sort(key=lambda f: (_numeric_id(str(f.get("id_", ""))), str(f.get("id_", ""))))
        return [self._file_result(file_obj) for file_obj in files]

    def _tool_search_files_by_filename(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        filename = args["filename"]
        files = self._all_files()
        matches = [
            f for f in files if filename.lower() in str(f.get("filename", "")).lower()
        ]
        matches.sort(key=lambda f: (_numeric_id(str(f.get("id_", ""))), str(f.get("id_", ""))))
        return [self._file_result(file_obj) for file_obj in matches]

    def _tool_search_files(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        query = args["query"].lower()
        matches = [
            f
            for f in self._all_files()
            if query in str(f.get("content", "")).lower()
        ]
        matches.sort(key=lambda f: (_numeric_id(str(f.get("id_", ""))), str(f.get("id_", ""))))
        return [self._file_result(file_obj) for file_obj in matches]

    def _tool_get_file_by_id(self, args: dict[str, Any]) -> dict[str, Any]:
        file_id = str(args["file_id"])
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise _ToolError(f"File with id {file_id} not found.")
        return self._file_result(file_obj)

    def _tool_create_file(self, args: dict[str, Any]) -> dict[str, Any]:
        filename = args["filename"]
        content = args["content"]
        file_id = self._new_file_id()
        file_obj = {
            "content": content,
            "filename": filename,
            "id_": file_id,
            "last_modified": self._clock,
            "owner": self._calendar["account_email"],
            "shared_with": {},
            "size": len(content),
        }
        self._new_files.append(file_obj)
        self._created_file_names[file_id] = filename
        return self._file_result(file_obj)

    def _tool_append_to_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file_id = str(args["file_id"])
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise _ToolError(f"File with id {file_id} not found.")
        file_obj["content"] = str(file_obj.get("content", "")) + args["content"]
        file_obj["size"] = len(file_obj["content"])
        file_obj["last_modified"] = self._clock
        return self._file_result(file_obj)

    def _tool_delete_file(self, args: dict[str, Any]) -> dict[str, Any]:
        key = str(args["file_id"])
        # The tool's schema names the argument file_id, while its description
        # says filename; accept an exact filename as a fallback too.
        file_obj = self._find_file(key)
        if file_obj is None:
            file_obj = self._find_file_by_filename(key)
        if file_obj is None:
            raise _ToolError(f"File with id {key} not found.")
        runtime_id = str(file_obj.get("id_", ""))
        if runtime_id in self._files:
            removed = self._files.pop(runtime_id)
        else:
            removed = None
            for index, candidate in enumerate(self._new_files):
                if str(candidate.get("id_", "")) == runtime_id:
                    removed = self._new_files.pop(index)
                    break
            if removed is None:
                raise _ToolError(f"File with id {key} not found.")
        return self._file_result(removed)

    def _tool_share_file(self, args: dict[str, Any]) -> dict[str, Any]:
        file_id = str(args["file_id"])
        file_obj = self._find_file(file_id)
        if file_obj is None:
            raise _ToolError(f"File with id {file_id} not found.")
        email = args["email"]
        permission = args["permission"]
        file_obj.setdefault("shared_with", {})[email] = permission
        return self._file_result(file_obj)


__all__ = ["Env"]
