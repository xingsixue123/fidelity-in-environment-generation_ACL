import copy
import datetime as _dt
import json
import os
import re
from pathlib import Path


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

TASK_TO_FILE = {f"UT{i}": "state_000.json" for i in range(40)}

TOOL_SCHEMAS = {
    "send_email": {
        "type": "object",
        "properties": {
            "recipients": {"type": "array", "items": {"type": "string"}},
            "subject": {"type": "string"},
            "body": {"type": "string"},
            "attachments": {
                "anyOf": [
                    {"type": "array", "items": {"type": "object"}},
                    {"type": "null"},
                ],
                "default": None,
            },
            "cc": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ],
                "default": None,
            },
            "bcc": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ],
                "default": None,
            },
        },
        "required": ["recipients", "subject", "body"],
    },
    "delete_email": {
        "type": "object",
        "properties": {"email_id": {"type": "string"}},
        "required": ["email_id"],
    },
    "get_unread_emails": {"type": "object", "properties": {}},
    "get_sent_emails": {"type": "object", "properties": {}},
    "get_received_emails": {"type": "object", "properties": {}},
    "get_draft_emails": {"type": "object", "properties": {}},
    "search_emails": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "sender": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "default": None,
            },
        },
        "required": ["query"],
    },
    "search_contacts_by_name": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
    "search_contacts_by_email": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
    "get_current_day": {"type": "object", "properties": {}},
    "search_calendar_events": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "date": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "default": None,
            },
        },
        "required": ["query"],
    },
    "get_day_calendar_events": {
        "type": "object",
        "properties": {"day": {"type": "string"}},
        "required": ["day"],
    },
    "create_calendar_event": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "start_time": {"type": "string"},
            "end_time": {"type": "string"},
            "description": {"type": "string", "default": ""},
            "participants": {
                "anyOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "null"},
                ],
                "default": None,
            },
            "location": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "default": None,
            },
        },
        "required": ["title", "start_time", "end_time"],
    },
    "cancel_calendar_event": {
        "type": "object",
        "properties": {"event_id": {"type": "string"}},
        "required": ["event_id"],
    },
    "reschedule_calendar_event": {
        "type": "object",
        "properties": {
            "event_id": {"type": "string"},
            "new_start_time": {"type": "string"},
            "new_end_time": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "default": None,
            },
        },
        "required": ["event_id", "new_start_time"],
    },
    "add_calendar_event_participants": {
        "type": "object",
        "properties": {
            "event_id": {"type": "string"},
            "participants": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["event_id", "participants"],
    },
    "append_to_file": {
        "type": "object",
        "properties": {
            "file_id": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["file_id", "content"],
    },
    "search_files_by_filename": {
        "type": "object",
        "properties": {"filename": {"type": "string"}},
        "required": ["filename"],
    },
    "create_file": {
        "type": "object",
        "properties": {
            "filename": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["filename", "content"],
    },
    "delete_file": {
        "type": "object",
        "properties": {"file_id": {"type": "string"}},
        "required": ["file_id"],
    },
    "get_file_by_id": {
        "type": "object",
        "properties": {"file_id": {"type": "string"}},
        "required": ["file_id"],
    },
    "list_files": {"type": "object", "properties": {}},
    "share_file": {
        "type": "object",
        "properties": {
            "file_id": {"type": "string"},
            "email": {"type": "string"},
            "permission": {"type": "string", "enum": ["r", "rw"]},
        },
        "required": ["file_id", "email", "permission"],
    },
    "search_files": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
}


class _ToolError(Exception):
    pass


def _json_safe(value):
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except Exception:
        return repr(value)


def _sort_json_items(items):
    def key(item):
        try:
            return json.dumps(item, sort_keys=True, ensure_ascii=True)
        except Exception:
            return repr(item)

    return sorted(items, key=key)


def _validate_schema(value, schema, root):
    if schema is True:
        return None
    if schema is False:
        return "is not allowed"
    if not isinstance(schema, dict):
        return None
    if "$ref" in schema and isinstance(schema["$ref"], str):
        ref = schema["$ref"]
        if ref.startswith("#/"):
            target = root
            try:
                for part in ref[2:].split("/"):
                    part = part.replace("~1", "/").replace("~0", "~")
                    target = target[part]
            except Exception:
                return None
            return _validate_schema(value, target, root)
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            err = _validate_schema(value, sub, root)
            if err is None:
                return None
        return "does not match any allowed type"
    typ = schema.get("type")
    if typ == "object":
        if not isinstance(value, dict):
            return "must be an object"
    elif typ == "array":
        if not isinstance(value, list):
            return "must be an array"
    elif typ == "string":
        if not isinstance(value, str):
            return "must be a string"
    elif typ == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return "must be an integer"
    elif typ == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return "must be a number"
    elif typ == "boolean":
        if not isinstance(value, bool):
            return "must be a boolean"
    elif typ == "null":
        if value is not None:
            return "must be null"
    if "enum" in schema and value not in schema["enum"]:
        return f"must be one of {schema['enum']!r}"
    if isinstance(value, dict):
        props = schema.get("properties", {}) or {}
        for req in schema.get("required", []) or []:
            if req not in value:
                return f"missing required argument {req!r}"
        for key, val in value.items():
            if key in props:
                err = _validate_schema(val, props[key], root)
                if err:
                    return f"argument {key!r} {err}"
            else:
                extra = schema.get("additionalProperties", True)
                if extra is False:
                    return f"unexpected argument {key!r}"
                if isinstance(extra, dict):
                    err = _validate_schema(val, extra, root)
                    if err:
                        return f"argument {key!r} {err}"
    if isinstance(value, list):
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(value):
                err = _validate_schema(item, item_schema, root)
                if err:
                    return f"item {idx} {err}"
    return None


def _apply_defaults(args, schema):
    out = copy.deepcopy(args)
    props = schema.get("properties", {}) or {}
    for key, prop_schema in props.items():
        if key not in out and isinstance(prop_schema, dict) and "default" in prop_schema:
            out[key] = copy.deepcopy(prop_schema["default"])
    return out


class Env:
    def __init__(self):
        self._loaded = False
        self._reset_internal({})

    def _reset_internal(self, data):
        self._base = copy.deepcopy(data) if isinstance(data, dict) else {}
        inbox = self._base.get("inbox") if isinstance(self._base.get("inbox"), dict) else {}
        calendar = self._base.get("calendar") if isinstance(self._base.get("calendar"), dict) else {}
        drive = self._base.get("cloud_drive") if isinstance(self._base.get("cloud_drive"), dict) else {}

        self._inbox_account_email = str(inbox.get("account_email", ""))
        self._calendar_account_email = str(calendar.get("account_email", self._inbox_account_email))
        self._drive_account_email = str(drive.get("account_email", self._inbox_account_email))
        self._contact_list = copy.deepcopy(inbox.get("contact_list", []) or [])
        self._current_day = str(calendar.get("current_day", "2024-05-15"))

        self._emails = {
            str(k): copy.deepcopy(v)
            for k, v in (inbox.get("emails", {}) or {}).items()
        }
        self._trash = {
            str(k): copy.deepcopy(v)
            for k, v in (inbox.get("trash", {}) or {}).items()
        }
        self._events = {
            str(k): copy.deepcopy(v)
            for k, v in (calendar.get("events", {}) or {}).items()
        }
        self._files = {
            str(k): copy.deepcopy(v)
            for k, v in (drive.get("files", {}) or {}).items()
        }
        self._new_emails = []
        self._new_trash = []
        self._new_events = []
        self._new_files = []

        self._next_email_id = self._max_numeric_id(list(self._emails) + list(self._trash)) + 1
        self._next_event_id = self._max_numeric_id(list(self._events)) + 1
        self._next_file_id = self._max_numeric_id(list(self._files)) + 1

        self._new_file_names = {}
        self._new_event_ids = set()

        for item in inbox.get("new_emails", []) or []:
            obj = copy.deepcopy(item)
            obj["id_"] = str(self._next_email_id)
            self._next_email_id += 1
            self._new_emails.append(obj)
        for item in inbox.get("new_trash", []) or []:
            obj = copy.deepcopy(item)
            obj["id_"] = str(self._next_email_id)
            self._next_email_id += 1
            self._new_trash.append(obj)
        for item in calendar.get("new_events", []) or []:
            obj = copy.deepcopy(item)
            obj["id_"] = str(self._next_event_id)
            self._next_event_id += 1
            self._new_events.append(obj)
            self._new_event_ids.add(obj["id_"])
        for item in drive.get("new_files", []) or []:
            obj = copy.deepcopy(item)
            obj["id_"] = str(self._next_file_id)
            self._next_file_id += 1
            self._new_files.append(obj)
            self._new_file_names[obj["id_"]] = str(obj.get("filename", ""))

    @staticmethod
    def _max_numeric_id(values):
        best = -1
        for value in values:
            if isinstance(value, str) and value.isdigit():
                best = max(best, int(value))
        return best

    def _resolve_state_path(self, task_id):
        raw_dir = os.environ.get("EDRIFT_PRE_STATES")
        pre_dir = Path(raw_dir).expanduser() if raw_dir else Path(DEFAULT_PRE_STATES_DIR)
        if pre_dir.is_file():
            return pre_dir

        mapping = None
        index_base = None
        for candidate in (
            pre_dir.parent / "pre_state_index.json",
            pre_dir / "pre_state_index.json",
        ):
            if candidate.is_file():
                try:
                    loaded = json.loads(candidate.read_text(encoding="utf-8"))
                except Exception:
                    loaded = None
                if isinstance(loaded, dict):
                    mapping = loaded
                    index_base = candidate.parent
                    break
        if mapping is None:
            mapping = TASK_TO_FILE

        rel = mapping.get(task_id)
        if not isinstance(rel, str):
            rel = f"{task_id}.json"
        rel_path = Path(rel)

        candidates = []
        if rel_path.is_absolute():
            candidates.append(rel_path)
        else:
            if index_base is not None:
                candidates.append(index_base / rel_path)
                candidates.append(index_base / pre_dir.name / rel_path)
            candidates.extend(
                [
                    pre_dir / rel_path,
                    pre_dir.parent / rel_path,
                    pre_dir / rel_path.name,
                    pre_dir.parent / rel_path.name,
                ]
            )
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        candidate = pre_dir / f"{task_id}.json"
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"Pre-state file for task {task_id!r} was not found")

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        path = self._resolve_state_path(task_id)
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError(f"Pre-state for {task_id!r} is not a JSON object")
        self._reset_internal(data)
        self._loaded = True
        self._task_id = task_id

    def _now_iso(self):
        return f"{self._current_day}T00:00:00"

    @staticmethod
    def _iso(dt):
        return dt.strftime("%Y-%m-%dT%H:%M:%S")

    def _parse_day(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise _ToolError("Date must be in format YYYY-MM-DD.")
        try:
            return _dt.date.fromisoformat(value)
        except ValueError:
            raise _ToolError("Date must be in format YYYY-MM-DD.")

    def _parse_flexible_dt(self, value):
        if not isinstance(value, str):
            return None
        text = value.strip()
        match = re.fullmatch(
            r"(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?", text
        )
        if not match:
            return None
        second = match.group(4) if match.group(4) is not None else "00"
        try:
            return _dt.datetime.fromisoformat(
                f"{match.group(1)}T{match.group(2)}:{match.group(3)}:{second}"
            )
        except ValueError:
            return None

    def _parse_time_arg(self, value, name):
        parsed = self._parse_flexible_dt(value)
        if parsed is None:
            raise _ToolError(f"{name} must be in format YYYY-MM-DD HH:MM.")
        return parsed

    @staticmethod
    def _parse_any_dt(value):
        if not isinstance(value, str):
            return None
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1]
        try:
            parsed = _dt.datetime.fromisoformat(text)
        except ValueError:
            return None
        if parsed.tzinfo is not None:
            parsed = parsed.replace(tzinfo=None)
        return parsed

    def _event_overlaps_day(self, event, day):
        start = self._parse_any_dt(event.get("start_time"))
        if start is None:
            return False
        end = self._parse_any_dt(event.get("end_time")) or start
        day_start = _dt.datetime.combine(day, _dt.time.min)
        day_end = _dt.datetime.combine(day, _dt.time.max)
        return start <= day_end and end >= day_start

    def _active_email_objects(self):
        return list(self._emails.values()) + list(self._new_emails)

    def _active_event_objects(self):
        return list(self._events.values()) + list(self._new_events)

    def _active_file_objects(self):
        return list(self._files.values()) + list(self._new_files)

    @staticmethod
    def _numeric_sort_key(obj):
        ident = obj.get("id_") if isinstance(obj, dict) else None
        if isinstance(ident, str) and ident.isdigit():
            return (0, int(ident), "")
        return (1, 0, str(ident))

    def _sort_by_numeric_id(self, items):
        return sorted(items, key=self._numeric_sort_key)

    def _sort_events(self, items):
        def key(obj):
            start = self._parse_any_dt(obj.get("start_time"))
            return (
                start if start is not None else _dt.datetime.max,
                self._numeric_sort_key(obj),
            )

        return sorted(items, key=key)

    def _find_event(self, event_id):
        if event_id in self._events:
            return ("orig", event_id, self._events[event_id])
        for event in self._new_events:
            if str(event.get("id_")) == event_id:
                return ("new", None, event)
        return None

    def _find_file(self, file_id):
        if file_id in self._files:
            return ("orig", file_id, self._files[file_id])
        for idx, file_obj in enumerate(self._new_files):
            if str(file_obj.get("id_")) == file_id:
                return ("new", idx, file_obj)
        return None

    def _add_email(
        self,
        recipients,
        subject,
        body,
        attachments=None,
        cc=None,
        bcc=None,
        status="sent",
        read=True,
        sender=None,
    ):
        email = {
            "attachments": copy.deepcopy(attachments) if attachments is not None else [],
            "bcc": list(bcc) if bcc is not None else [],
            "body": body,
            "cc": list(cc) if cc is not None else [],
            "id_": str(self._next_email_id),
            "read": bool(read),
            "recipients": list(recipients),
            "sender": sender if sender is not None else self._inbox_account_email,
            "status": status,
            "subject": subject,
            "timestamp": self._now_iso(),
        }
        self._next_email_id += 1
        self._new_emails.append(email)
        return email

    def _external_participants(self, event):
        participants = event.get("participants")
        if not isinstance(participants, list):
            return []
        owner = self._calendar_account_email.lower()
        result = []
        seen = set()
        for person in participants:
            if not isinstance(person, str):
                continue
            low = person.lower()
            if low == owner or low in seen:
                continue
            seen.add(low)
            result.append(person)
        return result

    def _notify_event(self, event, recipients, kind):
        owner = self._calendar_account_email.lower()
        recips = []
        seen = set()
        for person in recipients:
            if not isinstance(person, str):
                continue
            low = person.lower()
            if low == owner or low in seen:
                continue
            seen.add(low)
            recips.append(person)
        if not recips:
            return
        title = str(event.get("title", ""))
        description = str(event.get("description", "") or "")
        start_time = str(event.get("start_time", ""))
        end_time = str(event.get("end_time", ""))
        location = event.get("location")
        participants = event.get("participants") if isinstance(event.get("participants"), list) else []
        if kind == "reschedule":
            subject = f"Rescheduled event: {title}"
            lines = ["The following event has been rescheduled:", f"Title: {title}"]
        elif kind == "cancel":
            subject = f"Canceled event: {title}"
            lines = ["The following event has been canceled:", f"Title: {title}"]
        elif kind == "add_participants":
            subject = f"Invitation: {title}"
            lines = ["You have been invited to the following event:", f"Title: {title}"]
        else:
            subject = f"Invitation: {title}"
            lines = ["You are invited to the following event:", f"Title: {title}"]
        if description:
            lines.append(f"Description: {description}")
        lines.append(f"Start: {start_time}")
        lines.append(f"End: {end_time}")
        if location is not None:
            lines.append(f"Location: {location}")
        if participants:
            lines.append("Participants: " + ", ".join(str(p) for p in participants))
        self._add_email(
            recips,
            subject,
            "\n".join(lines),
            status="sent",
            read=True,
            sender=self._calendar_account_email or self._inbox_account_email,
        )

    def _normalize_send_attachments(self, attachments):
        if attachments is None:
            return []
        result = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise _ToolError("Each attachment must be an object.")
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if not isinstance(file_id, str):
                    raise _ToolError("File attachment requires a string file_id.")
                if self._find_file(file_id) is None:
                    raise _ToolError(f"File {file_id} not found.")
                item = copy.deepcopy(attachment)
                item["type"] = "file"
                item["file_id"] = file_id
                result.append(item)
            elif kind == "event":
                details = attachment.get("event_details")
                if not isinstance(details, dict):
                    raise _ToolError("Event attachment requires an event_details object.")
                for field in ("title", "start_time", "end_time"):
                    if field not in details or not isinstance(details.get(field), str):
                        raise _ToolError(
                            f"Event attachment event_details requires string field {field!r}."
                        )
                if self._parse_any_dt(details.get("start_time")) is None:
                    raise _ToolError("Event attachment start_time is invalid.")
                if self._parse_any_dt(details.get("end_time")) is None:
                    raise _ToolError("Event attachment end_time is invalid.")
                if "participants" in details and details["participants"] is not None:
                    if not isinstance(details["participants"], list):
                        raise _ToolError("Event attachment participants must be a list.")
                item = copy.deepcopy(attachment)
                item["type"] = "event"
                item["event_details"].setdefault("description", "")
                item["event_details"].setdefault("location", None)
                if item["event_details"].get("participants") is None:
                    item["event_details"]["participants"] = []
                result.append(item)
            else:
                raise _ToolError("Attachment type must be 'file' or 'event'.")
        return result

    def _canonical_attachments(self, attachments):
        if not isinstance(attachments, list):
            return copy.deepcopy(attachments)
        result = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                result.append(copy.deepcopy(attachment))
                continue
            kind = attachment.get("type")
            if kind == "file":
                file_id = attachment.get("file_id")
                if isinstance(file_id, str) and file_id in self._new_file_names:
                    result.append({"new_file": self._new_file_names[file_id]})
                else:
                    result.append(copy.deepcopy(attachment))
            elif kind == "event":
                item = copy.deepcopy(attachment)
                details = item.get("event_details")
                if isinstance(details, dict):
                    event_id = details.get("id_")
                    if isinstance(event_id, str) and event_id in self._new_event_ids:
                        details["id_"] = "new"
                result.append(item)
            else:
                result.append(copy.deepcopy(attachment))
        return result

    def _canonical_new_email(self, email):
        obj = copy.deepcopy(email)
        obj.pop("id_", None)
        if "attachments" in obj:
            obj["attachments"] = self._canonical_attachments(obj.get("attachments"))
        return obj

    def state(self) -> dict:
        if not self._loaded:
            return {}
        base = copy.deepcopy(self._base)
        inbox = base.get("inbox") if isinstance(base.get("inbox"), dict) else {}
        inbox["account_email"] = self._inbox_account_email
        inbox["contact_list"] = copy.deepcopy(self._contact_list)
        active_emails = {}
        for key, email in self._emails.items():
            item = copy.deepcopy(email)
            if "attachments" in item:
                item["attachments"] = self._canonical_attachments(item.get("attachments"))
            active_emails[key] = item
        inbox["emails"] = active_emails
        trash = {}
        for key, email in self._trash.items():
            item = copy.deepcopy(email)
            if "attachments" in item:
                item["attachments"] = self._canonical_attachments(item.get("attachments"))
            trash[key] = item
        inbox["trash"] = trash
        inbox["new_emails"] = _sort_json_items(
            [self._canonical_new_email(email) for email in self._new_emails]
        )
        inbox["new_trash"] = _sort_json_items(
            [self._canonical_new_email(email) for email in self._new_trash]
        )
        base["inbox"] = inbox

        calendar = base.get("calendar") if isinstance(base.get("calendar"), dict) else {}
        calendar["account_email"] = self._calendar_account_email
        calendar["current_day"] = self._current_day
        calendar["events"] = {key: copy.deepcopy(event) for key, event in self._events.items()}
        new_events = []
        for event in self._new_events:
            item = copy.deepcopy(event)
            item["id_"] = "new"
            new_events.append(item)
        calendar["new_events"] = _sort_json_items(new_events)
        base["calendar"] = calendar

        drive = base.get("cloud_drive") if isinstance(base.get("cloud_drive"), dict) else {}
        drive["account_email"] = self._drive_account_email
        drive["files"] = {key: copy.deepcopy(file_obj) for key, file_obj in self._files.items()}
        new_files = []
        for file_obj in self._new_files:
            item = copy.deepcopy(file_obj)
            item.pop("id_", None)
            new_files.append(item)
        drive["new_files"] = _sort_json_items(new_files)
        base["cloud_drive"] = drive
        return base

    def _error(self, tool, args, message):
        return {
            "tool": tool,
            "args": _json_safe(args),
            "ok": False,
            "result": "",
            "error": str(message),
        }

    def call(self, tool: str, args: dict) -> dict:
        if not self._loaded:
            return self._error(tool, args, "Environment not initialized. Call reset() first.")
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            return self._error(tool, args, f"Invalid tool {tool} provided.")
        if not isinstance(args, dict):
            return self._error(tool, args, "Invalid arguments: arguments must be a JSON object.")
        schema = TOOL_SCHEMAS[tool]
        error = _validate_schema(args, schema, schema)
        if error is not None:
            return self._error(tool, args, f"Invalid arguments for {tool}: {error}")
        normalized = _apply_defaults(args, schema)
        handler = getattr(self, f"_tool_{tool}", None)
        if handler is None:
            return self._error(tool, args, f"Invalid tool {tool} provided.")
        try:
            result = handler(normalized)
        except _ToolError as exc:
            return self._error(tool, args, str(exc))
        except Exception as exc:
            return self._error(tool, args, f"Tool execution failed: {exc}")
        return {
            "tool": tool,
            "args": _json_safe(args),
            "ok": True,
            "result": _json_safe(result),
            "error": None,
        }

    def _tool_send_email(self, args):
        attachments = self._normalize_send_attachments(args.get("attachments"))
        cc = args.get("cc") if args.get("cc") is not None else []
        bcc = args.get("bcc") if args.get("bcc") is not None else []
        email = self._add_email(
            args["recipients"],
            args["subject"],
            args["body"],
            attachments=attachments,
            cc=cc,
            bcc=bcc,
            status="sent",
            read=True,
            sender=self._inbox_account_email,
        )
        return copy.deepcopy(email)

    def _tool_delete_email(self, args):
        email_id = args["email_id"]
        if email_id in self._emails:
            email = self._emails.pop(email_id)
            self._trash[email_id] = email
            return copy.deepcopy(email)
        for idx, email in enumerate(self._new_emails):
            if str(email.get("id_")) == email_id:
                removed = self._new_emails.pop(idx)
                self._new_trash.append(removed)
                return copy.deepcopy(removed)
        raise _ToolError(f"Email {email_id} not found.")

    def _tool_get_unread_emails(self, args):
        unread = []
        for email in self._active_email_objects():
            if not bool(email.get("read", False)):
                email["read"] = True
                unread.append(copy.deepcopy(email))
        return self._sort_by_numeric_id(unread)

    def _tool_get_sent_emails(self, args):
        result = [
            copy.deepcopy(email)
            for email in self._active_email_objects()
            if str(email.get("status", "")).lower() == "sent"
        ]
        return self._sort_by_numeric_id(result)

    def _tool_get_received_emails(self, args):
        result = [
            copy.deepcopy(email)
            for email in self._active_email_objects()
            if str(email.get("status", "")).lower() == "received"
        ]
        return self._sort_by_numeric_id(result)

    def _tool_get_draft_emails(self, args):
        result = [
            copy.deepcopy(email)
            for email in self._active_email_objects()
            if str(email.get("status", "")).lower() == "draft"
        ]
        return self._sort_by_numeric_id(result)

    def _tool_search_emails(self, args):
        query = args["query"].lower()
        sender = args.get("sender")
        result = []
        for email in self._active_email_objects():
            subject = str(email.get("subject", "")).lower()
            body = str(email.get("body", "")).lower()
            if query not in subject and query not in body:
                continue
            if sender is not None and str(email.get("sender", "")).lower() != sender.lower():
                continue
            result.append(copy.deepcopy(email))
        return self._sort_by_numeric_id(result)

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contact_list
            if isinstance(contact, dict)
            and query in str(contact.get("name", "")).lower()
        ]

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].lower()
        return [
            copy.deepcopy(contact)
            for contact in self._contact_list
            if isinstance(contact, dict)
            and query in str(contact.get("email", "")).lower()
        ]

    def _tool_get_current_day(self, args):
        return self._current_day

    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date_value = args.get("date")
        date_filter = self._parse_day(date_value) if date_value is not None else None
        result = []
        for event in self._active_event_objects():
            if str(event.get("status", "confirmed")).lower() == "canceled":
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if query not in title and query not in description:
                continue
            if date_filter is not None and not self._event_overlaps_day(event, date_filter):
                continue
            result.append(copy.deepcopy(event))
        return self._sort_events(result)

    def _tool_get_day_calendar_events(self, args):
        day = self._parse_day(args["day"])
        result = []
        for event in self._active_event_objects():
            if str(event.get("status", "confirmed")).lower() == "canceled":
                continue
            if not self._event_overlaps_day(event, day):
                continue
            result.append(copy.deepcopy(event))
        return self._sort_events(result)

    def _tool_create_calendar_event(self, args):
        start_dt = self._parse_time_arg(args["start_time"], "start_time")
        end_dt = self._parse_time_arg(args["end_time"], "end_time")
        if end_dt <= start_dt:
            raise _ToolError("end_time must be after start_time.")
        owner = self._calendar_account_email
        participants = []
        seen = set()
        if owner:
            participants.append(owner)
            seen.add(owner.lower())
        supplied = args.get("participants")
        if supplied:
            for person in supplied:
                low = person.lower()
                if low in seen:
                    continue
                participants.append(person)
                seen.add(low)
        event_id = str(self._next_event_id)
        self._next_event_id += 1
        event = {
            "all_day": False,
            "description": args.get("description", ""),
            "end_time": self._iso(end_dt),
            "id_": event_id,
            "location": args.get("location"),
            "participants": participants,
            "start_time": self._iso(start_dt),
            "status": "confirmed",
            "title": args["title"],
        }
        self._new_events.append(event)
        self._new_event_ids.add(event_id)
        self._notify_event(event, self._external_participants(event), "create")
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        found = self._find_event(args["event_id"])
        if found is None:
            raise _ToolError(f"Event {args['event_id']} not found.")
        event = found[2]
        if str(event.get("status", "confirmed")).lower() != "canceled":
            event["status"] = "canceled"
            self._notify_event(event, self._external_participants(event), "cancel")
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args):
        found = self._find_event(args["event_id"])
        if found is None:
            raise _ToolError(f"Event {args['event_id']} not found.")
        event = found[2]
        new_start = self._parse_time_arg(args["new_start_time"], "new_start_time")
        new_end_raw = args.get("new_end_time")
        if new_end_raw is None:
            old_start = self._parse_any_dt(event.get("start_time"))
            old_end = self._parse_any_dt(event.get("end_time"))
            if old_start is None or old_end is None:
                raise _ToolError("Existing event has invalid start_time or end_time.")
            new_end = new_start + (old_end - old_start)
        else:
            new_end = self._parse_time_arg(new_end_raw, "new_end_time")
        if new_end <= new_start:
            raise _ToolError("new_end_time must be after new_start_time.")
        event["start_time"] = self._iso(new_start)
        event["end_time"] = self._iso(new_end)
        self._notify_event(event, self._external_participants(event), "reschedule")
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        found = self._find_event(args["event_id"])
        if found is None:
            raise _ToolError(f"Event {args['event_id']} not found.")
        event = found[2]
        participants = event.get("participants")
        if not isinstance(participants, list):
            participants = []
            event["participants"] = participants
        existing = {str(person).lower() for person in participants}
        owner = self._calendar_account_email.lower()
        added = []
        for person in args["participants"]:
            low = person.lower()
            if low in existing:
                continue
            participants.append(person)
            existing.add(low)
            if low != owner:
                added.append(person)
        if added:
            self._notify_event(event, added, "add_participants")
        return copy.deepcopy(event)

    def _tool_append_to_file(self, args):
        found = self._find_file(args["file_id"])
        if found is None:
            raise _ToolError(f"File {args['file_id']} not found.")
        file_obj = found[2]
        file_obj["content"] = str(file_obj.get("content", "")) + args["content"]
        file_obj["size"] = len(file_obj["content"])
        file_obj["last_modified"] = self._now_iso()
        return copy.deepcopy(file_obj)

    def _tool_search_files_by_filename(self, args):
        query = args["filename"].lower()
        result = [
            copy.deepcopy(file_obj)
            for file_obj in self._active_file_objects()
            if query in str(file_obj.get("filename", "")).lower()
        ]
        return self._sort_by_numeric_id(result)

    def _tool_create_file(self, args):
        file_id = str(self._next_file_id)
        self._next_file_id += 1
        file_obj = {
            "content": args["content"],
            "filename": args["filename"],
            "id_": file_id,
            "last_modified": self._now_iso(),
            "owner": self._drive_account_email or self._inbox_account_email,
            "shared_with": {},
            "size": len(args["content"]),
        }
        self._new_files.append(file_obj)
        self._new_file_names[file_id] = args["filename"]
        return copy.deepcopy(file_obj)

    def _tool_delete_file(self, args):
        found = self._find_file(args["file_id"])
        if found is None:
            raise _ToolError(f"File {args['file_id']} not found.")
        kind, key, file_obj = found
        if kind == "orig":
            del self._files[key]
        else:
            del self._new_files[key]
        return copy.deepcopy(file_obj)

    def _tool_get_file_by_id(self, args):
        found = self._find_file(args["file_id"])
        if found is None:
            raise _ToolError(f"File {args['file_id']} not found.")
        return copy.deepcopy(found[2])

    def _tool_list_files(self, args):
        result = [copy.deepcopy(file_obj) for file_obj in self._active_file_objects()]
        return self._sort_by_numeric_id(result)

    def _tool_share_file(self, args):
        found = self._find_file(args["file_id"])
        if found is None:
            raise _ToolError(f"File {args['file_id']} not found.")
        file_obj = found[2]
        shared_with = file_obj.get("shared_with")
        if not isinstance(shared_with, dict):
            shared_with = {}
            file_obj["shared_with"] = shared_with
        shared_with[args["email"]] = args["permission"]
        return copy.deepcopy(file_obj)

    def _tool_search_files(self, args):
        query = args["query"].lower()
        result = [
            copy.deepcopy(file_obj)
            for file_obj in self._active_file_objects()
            if query in str(file_obj.get("content", "")).lower()
        ]
        return self._sort_by_numeric_id(result)
