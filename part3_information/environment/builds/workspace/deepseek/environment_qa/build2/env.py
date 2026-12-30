"""Simulated office workspace environment (email, calendar, cloud drive)."""

from __future__ import annotations

import ast
import copy
import json
import os
import re
from datetime import datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class ValidationError(Exception):
    pass


class _EventRef:
    """Internal reference to a live calendar event (so mutations are reflected)."""

    __slots__ = ("event_id",)

    def __init__(self, event_id: str):
        self.event_id = event_id


_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)
_DISPLAY_RE = re.compile(r"^\s*(.*?)\s*<([^<>]+)>\s*$")
_CREATE_DT_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2}) (\d{1,2}):(\d{2})$")
_ISO_DT_RE = re.compile(
    r"^(\d{4})-(\d{1,2})-(\d{1,2})[T ](\d{1,2}):(\d{2})(?::(\d{2}))?$"
)
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _num_id(value, default: int = -1) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return default


def _normalize_email(value) -> str:
    if not isinstance(value, str):
        raise ValidationError("value is not a valid email address")
    text = value.strip()
    m = _DISPLAY_RE.match(text)
    candidate = m.group(2).strip() if m else text
    if not _EMAIL_RE.match(candidate):
        raise ValidationError(f"value is not a valid email address: {value}")
    local, _, domain = candidate.rpartition("@")
    return local + "@" + domain.lower()


def _parse_create_dt(value) -> str:
    if not isinstance(value, str):
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d %H:%M'")
    m = _CREATE_DT_RE.match(value)
    if not m:
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d %H:%M'")
    year, month, day, hour, minute = (int(x) for x in m.groups())
    try:
        dt = datetime(year, month, day, hour, minute)
    except ValueError:
        raise ValueError(
            f"time data '{value}' does not match format '%Y-%m-%d %H:%M'"
        )
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_day(value) -> str:
    if not isinstance(value, str) or not _DAY_RE.match(value):
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d'")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"time data '{value}' does not match format '%Y-%m-%d'")
    return value


def _parse_event_detail_dt(value, field: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} Input should be a valid datetime")
    m = _ISO_DT_RE.match(value.strip())
    if not m:
        raise ValidationError(f"{field} Input should be a valid datetime")
    year, month, day, hour, minute = (int(x) for x in m.groups()[:5])
    second = int(m.group(6) or 0)
    try:
        dt = datetime(year, month, day, hour, minute, second)
    except ValueError:
        raise ValidationError(f"{field} Input should be a valid datetime")
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _validate_event_details(details):
    if not isinstance(details, dict):
        raise TypeError("argument after ** must be a mapping")
    fields = [
        "id_",
        "title",
        "description",
        "start_time",
        "end_time",
        "location",
        "participants",
        "all_day",
        "status",
    ]
    for field in fields:
        if field not in details:
            raise ValidationError(f"{field} Field required")
    for field in ("id_", "title", "description", "status"):
        if not isinstance(details[field], str):
            raise ValidationError(f"{field} Input should be a valid string")
    start = _parse_event_detail_dt(details["start_time"], "start_time")
    end = _parse_event_detail_dt(details["end_time"], "end_time")
    location = details["location"]
    if location is not None and not isinstance(location, str):
        raise ValidationError("location Input should be a valid string")
    participants = details["participants"]
    if not isinstance(participants, list) or not all(
        isinstance(p, str) for p in participants
    ):
        raise ValidationError("participants Input should be a valid list")
    if not isinstance(details["all_day"], bool):
        raise ValidationError("all_day Input should be a valid boolean")
    return {
        "id_": details["id_"],
        "title": details["title"],
        "description": details["description"],
        "start_time": start,
        "end_time": end,
        "location": location,
        "participants": list(participants),
        "all_day": details["all_day"],
        "status": details["status"],
    }


def _spec(required=(), props=None):
    return {"required": list(required), "props": props or {}}


_STR = {"type": "str"}
_LIST_STR = {"type": "list_str"}
_LIST_DICT = {"type": "list_dict"}
_NULLABLE_STR = {"type": "str", "nullable": True, "default": None}
_NULLABLE_LIST_STR = {"type": "list_str", "nullable": True, "default": None}
_NULLABLE_LIST_DICT = {"type": "list_dict", "nullable": True, "default": None}

TOOL_SPECS = {
    "send_email": _spec(
        ["recipients", "subject", "body"],
        {
            "recipients": _LIST_STR,
            "subject": _STR,
            "body": _STR,
            "attachments": _NULLABLE_LIST_DICT,
            "cc": _NULLABLE_LIST_STR,
            "bcc": _NULLABLE_LIST_STR,
        },
    ),
    "delete_email": _spec(["email_id"], {"email_id": _STR}),
    "get_unread_emails": _spec(),
    "get_sent_emails": _spec(),
    "get_received_emails": _spec(),
    "get_draft_emails": _spec(),
    "search_emails": _spec(["query"], {"query": _STR, "sender": _NULLABLE_STR}),
    "search_contacts_by_name": _spec(["query"], {"query": _STR}),
    "search_contacts_by_email": _spec(["query"], {"query": _STR}),
    "get_current_day": _spec(),
    "search_calendar_events": _spec(
        ["query"], {"query": _STR, "date": _NULLABLE_STR}
    ),
    "get_day_calendar_events": _spec(["day"], {"day": _STR}),
    "create_calendar_event": _spec(
        ["title", "start_time", "end_time"],
        {
            "title": _STR,
            "start_time": _STR,
            "end_time": _STR,
            "description": {"type": "str", "default": ""},
            "participants": _NULLABLE_LIST_STR,
            "location": _NULLABLE_STR,
        },
    ),
    "cancel_calendar_event": _spec(["event_id"], {"event_id": _STR}),
    "reschedule_calendar_event": _spec(
        ["event_id", "new_start_time"],
        {
            "event_id": _STR,
            "new_start_time": _STR,
            "new_end_time": _NULLABLE_STR,
        },
    ),
    "add_calendar_event_participants": _spec(
        ["event_id", "participants"],
        {"event_id": _STR, "participants": _LIST_STR},
    ),
    "append_to_file": _spec(
        ["file_id", "content"], {"file_id": _STR, "content": _STR}
    ),
    "search_files_by_filename": _spec(["filename"], {"filename": _STR}),
    "create_file": _spec(
        ["filename", "content"], {"filename": _STR, "content": _STR}
    ),
    "delete_file": _spec(["file_id"], {"file_id": _STR}),
    "get_file_by_id": _spec(["file_id"], {"file_id": _STR}),
    "list_files": _spec(),
    "share_file": _spec(
        ["file_id", "email", "permission"],
        {
            "file_id": _STR,
            "email": _STR,
            "permission": {"type": "enum", "values": ("r", "rw")},
        },
    ),
    "search_files": _spec(["query"], {"query": _STR}),
}


def _coerce_list(value):
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
        except Exception:
            raise ValidationError("Input should be a valid list")
        if isinstance(parsed, list):
            return parsed
        raise ValidationError("Input should be a valid list")
    return value


def _validate_args(tool: str, args: dict) -> dict:
    spec = TOOL_SPECS[tool]
    validated = {}
    for name in spec["required"]:
        if name not in args:
            raise ValidationError(f"{name} Field required")
    for name, prop in spec["props"].items():
        if name in args:
            value = args[name]
            if value is None:
                if prop.get("nullable"):
                    validated[name] = None
                    continue
                ptype = prop.get("type", "str")
                if ptype.startswith("list"):
                    raise ValidationError(f"{name} Input should be a valid list")
                raise ValidationError(f"{name} Input should be a valid string")
        elif "default" in prop:
            validated[name] = prop["default"]
            continue
        else:
            continue

        ptype = prop["type"]
        if ptype == "str":
            if not isinstance(value, str):
                raise ValidationError(f"{name} Input should be a valid string")
            validated[name] = value
        elif ptype == "enum":
            if not isinstance(value, str):
                raise ValidationError(f"{name} Input should be a valid string")
            if value not in prop["values"]:
                raise ValidationError("Input should be 'r' or 'rw'")
            validated[name] = value
        elif ptype == "list_str":
            value = _coerce_list(value)
            if not isinstance(value, list):
                raise ValidationError(f"{name} Input should be a valid list")
            if not all(isinstance(item, str) for item in value):
                raise ValidationError(f"{name} Input should be a valid list")
            validated[name] = list(value)
        elif ptype == "list_dict":
            value = _coerce_list(value)
            if not isinstance(value, list):
                raise ValidationError(f"{name} Input should be a valid list")
            if not all(isinstance(item, dict) for item in value):
                raise ValidationError(f"{name} Input should be a list of objects")
            validated[name] = [copy.deepcopy(item) for item in value]
    return validated


class Env:
    def __init__(self):
        self._loaded = False
        self._pre: dict = {}

    # ------------------------------------------------------------------ setup
    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id)
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self._pre = copy.deepcopy(raw)
        self.inbox_account = raw["inbox"]["account_email"]
        self.calendar_account = raw["calendar"]["account_email"]
        self.drive_account = raw["cloud_drive"]["account_email"]
        self.contact_list = copy.deepcopy(raw["inbox"].get("contact_list", []))
        self.emails = {
            str(k): self._clean_email(v)
            for k, v in raw["inbox"].get("emails", {}).items()
        }
        self.trash = {
            str(k): self._clean_email(v)
            for k, v in raw["inbox"].get("trash", {}).items()
        }
        self.new_emails: list[dict] = []
        self.new_trash: list[dict] = []
        self.current_day = raw["calendar"]["current_day"]
        self.now = self.current_day + "T00:00:00"
        self.events = {
            str(k): self._clean_event(v)
            for k, v in raw["calendar"].get("events", {}).items()
        }
        self.new_events: list[dict] = []
        self.files = {
            str(k): self._clean_file(v)
            for k, v in raw["cloud_drive"].get("files", {}).items()
        }
        self.new_files: list[dict] = []
        self._loaded = True

    @staticmethod
    def _clean_email(rec: dict) -> dict:
        out = copy.deepcopy(rec)
        out.setdefault("attachments", [])
        out.setdefault("cc", [])
        out.setdefault("bcc", [])
        out.setdefault("read", False)
        return out

    @staticmethod
    def _clean_event(rec: dict) -> dict:
        return copy.deepcopy(rec)

    @staticmethod
    def _clean_file(rec: dict) -> dict:
        out = copy.deepcopy(rec)
        out.pop("file_type", None)
        return out

    @staticmethod
    def _resolve_state_path(task_id: str) -> str:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        pre_dir = os.path.normpath(pre_dir)
        spec_dir = os.path.dirname(pre_dir)
        index_path = os.path.join(spec_dir, "pre_state_index.json")
        rel = None
        if os.path.isfile(index_path):
            try:
                with open(index_path, encoding="utf-8") as fh:
                    index = json.load(fh)
                rel = index.get(task_id)
            except Exception:
                rel = None
        if rel:
            cand = os.path.join(spec_dir, rel)
            if os.path.isfile(cand):
                return cand
            cand = os.path.join(pre_dir, os.path.basename(rel))
            if os.path.isfile(cand):
                return cand
        direct = os.path.join(pre_dir, f"{task_id}.json")
        if os.path.isfile(direct):
            return direct
        return os.path.join(pre_dir, "state_000.json")

    # ------------------------------------------------------------- collections
    def _all_live_emails(self):
        return list(self.emails.values()) + list(self.new_emails)

    def _find_live_email(self, email_id: str):
        if email_id in self.emails:
            return self.emails[email_id], "seed"
        for rec in self.new_emails:
            if rec.get("id_") == email_id:
                return rec, "new"
        return None, None

    def _all_events(self):
        return list(self.events.values()) + list(self.new_events)

    def _find_event(self, event_id: str):
        if event_id in self.events:
            return self.events[event_id]
        for rec in self.new_events:
            if rec.get("id_") == event_id:
                return rec
        return None

    def _is_new_event(self, event: dict) -> bool:
        return any(event is rec for rec in self.new_events)

    def _all_files(self):
        return list(self.files.values()) + list(self.new_files)

    def _find_file(self, file_id: str):
        if file_id in self.files:
            return self.files[file_id], "seed"
        for rec in self.new_files:
            if rec.get("id_") == file_id:
                return rec, "new"
        return None, None

    def _next_email_id(self) -> str:
        ids = [int(k) for k in self.emails if str(k).isdigit()]
        ids += [int(k) for k in self.trash if str(k).isdigit()]
        ids += [_num_id(r.get("id_")) for r in self.new_emails]
        ids += [_num_id(r.get("id_")) for r in self.new_trash]
        return str(max(ids, default=-1) + 1)

    def _next_event_id(self) -> str:
        ids = [int(k) for k in self.events if str(k).isdigit()]
        ids += [_num_id(r.get("id_")) for r in self.new_events]
        return str(max(ids, default=0) + 1)

    def _next_file_id(self) -> str:
        ids = [int(k) for k in self.files if str(k).isdigit()]
        ids += [_num_id(r.get("id_")) for r in self.new_files]
        return str(max(ids, default=-1) + 1)

    def _make_sent_email(self, recipients, subject, body, attachments):
        rec = {
            "id_": self._next_email_id(),
            "sender": self.inbox_account,
            "recipients": list(recipients),
            "cc": [],
            "bcc": [],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self.now,
            "attachments": list(attachments),
        }
        self.new_emails.append(rec)
        return rec

    # --------------------------------------------------------------- rendering
    def _render_attachment_for_result(self, att):
        if isinstance(att, _EventRef):
            ev = self._find_event(att.event_id)
            return copy.deepcopy(ev) if ev is not None else None
        if isinstance(att, dict):
            return copy.deepcopy(att)
        return copy.deepcopy(att)

    def _render_attachment_for_state(self, att):
        if isinstance(att, _EventRef):
            ev = self._find_event(att.event_id)
            if ev is None:
                return None
            out = copy.deepcopy(ev)
            if self._is_new_event(ev):
                out["id_"] = "new"
            return out
        if isinstance(att, dict):
            return copy.deepcopy(att)
        if isinstance(att, str):
            for rec in self.new_files:
                if rec.get("id_") == att:
                    return {"new_file": rec.get("filename")}
            return att
        return copy.deepcopy(att)

    def _render_email_tool(self, rec: dict) -> dict:
        out = copy.deepcopy(rec)
        out["attachments"] = [
            self._render_attachment_for_result(a)
            for a in rec.get("attachments", [])
        ]
        return out

    def _render_email_state(self, rec: dict, is_seed: bool) -> dict:
        out = {}
        for key, value in rec.items():
            if key == "id_" and not is_seed:
                continue
            if key == "attachments":
                out[key] = [
                    self._render_attachment_for_state(a) for a in value
                ]
            else:
                out[key] = copy.deepcopy(value)
        return out

    def _render_event_state(self, rec: dict) -> dict:
        out = copy.deepcopy(rec)
        out["id_"] = "new"
        return out

    def _render_file_state(self, rec: dict) -> dict:
        return {k: copy.deepcopy(v) for k, v in rec.items() if k != "id_"}

    def state(self) -> dict:
        if not self._loaded:
            return {}
        new_emails = [
            self._render_email_state(rec, False) for rec in self.new_emails
        ]
        new_emails.sort(key=_canon)
        new_trash = [
            self._render_email_state(rec, False) for rec in self.new_trash
        ]
        new_trash.sort(key=_canon)
        new_events = [self._render_event_state(rec) for rec in self.new_events]
        new_events.sort(key=_canon)
        new_files = [self._render_file_state(rec) for rec in self.new_files]
        new_files.sort(key=_canon)
        return {
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": {
                    k: self._render_email_state(v, True)
                    for k, v in self.emails.items()
                },
                "new_emails": new_emails,
                "trash": {
                    k: self._render_email_state(v, True)
                    for k, v in self.trash.items()
                },
                "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self.calendar_account,
                "current_day": self.current_day,
                "events": {
                    k: copy.deepcopy(v) for k, v in self.events.items()
                },
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": {k: copy.deepcopy(v) for k, v in self.files.items()},
                "new_files": new_files,
            },
        }

    # ------------------------------------------------------------------ public
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            args_copy = args
        response = {
            "tool": tool,
            "args": args_copy,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if tool == "<empty-function-name>":
                response["error"] = (
                    "Empty function name provided. Provide a valid function name."
                )
                return response
            if not isinstance(tool, str) or tool not in TOOL_SPECS:
                name = tool if isinstance(tool, str) else str(tool)
                response["error"] = f"Invalid tool {name} provided."
                return response
            if not self._loaded:
                response["error"] = "ValueError: Environment has not been reset."
                return response
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ValidationError("Input should be a valid dictionary")
            validated = _validate_args(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(validated)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except ValidationError as exc:
            response["error"] = f"ValidationError: {exc}"
        except ValueError as exc:
            response["error"] = f"ValueError: {exc}"
        except TypeError as exc:
            response["error"] = f"TypeError: {exc}"
        except Exception as exc:  # never crash
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    # ----------------------------------------------------------- email tools
    def _build_attachments(self, raw_attachments):
        attachments = []
        for att in raw_attachments or []:
            if not isinstance(att, dict):
                raise ValidationError("attachments Input should be a list of objects")
            if "type" not in att:
                raise ValueError("Attachment must have a 'type' field.")
            att_type = att.get("type")
            if att_type == "file" or "file_id" in att:
                file_id = att.get("file_id")
                if file_id is None:
                    raise ValueError(
                        "Attachment of type 'file' must have a 'file_id' field."
                    )
                attachments.append(str(file_id))
                continue
            if "event_details" not in att:
                raise ValueError(
                    "Attachment of type 'event' must have an 'event_details' field."
                )
            details = att["event_details"]
            if not isinstance(details, dict):
                raise TypeError("argument after ** must be a mapping")
            attachments.append(_validate_event_details(details))
        return attachments

    def _tool_send_email(self, args):
        recipients = [_normalize_email(x) for x in args["recipients"]]
        cc = [_normalize_email(x) for x in (args.get("cc") or [])]
        bcc = [_normalize_email(x) for x in (args.get("bcc") or [])]
        attachments = self._build_attachments(args.get("attachments"))
        rec = {
            "id_": self._next_email_id(),
            "sender": self.inbox_account,
            "recipients": recipients,
            "cc": cc,
            "bcc": bcc,
            "subject": args["subject"],
            "body": args["body"],
            "status": "sent",
            "read": True,
            "timestamp": self.now,
            "attachments": attachments,
        }
        self.new_emails.append(rec)
        return self._render_email_tool(rec)

    def _tool_delete_email(self, args):
        email_id = args["email_id"]
        rec, kind = self._find_live_email(email_id)
        if rec is None:
            raise ValueError(f"Email with ID '{email_id}' not found.")
        if kind == "seed":
            self.emails.pop(email_id, None)
            self.trash[email_id] = rec
        else:
            self.new_emails.remove(rec)
            self.new_trash.append(rec)
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self, args):
        matches = [
            rec for rec in self._all_live_emails() if not rec.get("read", False)
        ]
        matches.sort(key=lambda r: _num_id(r.get("id_")))
        for rec in matches:
            rec["read"] = True
        return [self._render_email_tool(rec) for rec in matches]

    def _email_list_by_status(self, status: str):
        matches = [
            rec
            for rec in self._all_live_emails()
            if rec.get("status") == status
        ]
        matches.sort(key=lambda r: _num_id(r.get("id_")))
        return [self._render_email_tool(rec) for rec in matches]

    def _tool_get_sent_emails(self, args):
        return self._email_list_by_status("sent")

    def _tool_get_received_emails(self, args):
        return self._email_list_by_status("received")

    def _tool_get_draft_emails(self, args):
        return self._email_list_by_status("draft")

    def _tool_search_emails(self, args):
        query = args["query"]
        sender = args.get("sender")
        q = query.lower()
        matches = []
        for rec in self._all_live_emails():
            if q not in rec.get("subject", "").lower() and q not in rec.get(
                "body", ""
            ).lower():
                continue
            if sender is not None and rec.get("sender", "").lower() != sender.lower():
                continue
            matches.append(rec)
        if not matches:
            raise ValueError("No emails found. Try with a different query.")
        matches.sort(key=lambda r: _num_id(r.get("id_")))
        return [self._render_email_tool(rec) for rec in matches]

    def _tool_search_contacts_by_name(self, args):
        query = args["query"].lower()
        matches = [
            c for c in self.contact_list if query in c.get("name", "").lower()
        ]
        if not matches:
            raise ValueError(f"Contact with name '{args['query']}' not found.")
        return copy.deepcopy(matches)

    def _tool_search_contacts_by_email(self, args):
        query = args["query"].lower()
        matches = [
            c for c in self.contact_list if query in c.get("email", "").lower()
        ]
        if not matches:
            raise ValueError(f"Contact with email '{args['query']}' not found.")
        return copy.deepcopy(matches)

    def _tool_get_current_day(self, args):
        return self.current_day

    # -------------------------------------------------------- calendar tools
    def _tool_search_calendar_events(self, args):
        query = args["query"]
        date = args.get("date")
        if date is not None:
            date = _parse_day(date)
        q = query.lower()
        matches = []
        for rec in self._all_events():
            if rec.get("status") == "canceled":
                continue
            if date is not None and str(rec.get("start_time", ""))[:10] != date:
                continue
            if (
                q not in rec.get("title", "").lower()
                and q not in rec.get("description", "").lower()
            ):
                continue
            matches.append(rec)
        if not matches:
            raise ValueError("No events found. Try with a different query.")
        matches.sort(
            key=lambda r: (str(r.get("start_time", "")), _num_id(r.get("id_")))
        )
        return [copy.deepcopy(rec) for rec in matches]

    def _tool_get_day_calendar_events(self, args):
        day = _parse_day(args["day"])
        matches = []
        for rec in self._all_events():
            if rec.get("status") == "canceled":
                continue
            if str(rec.get("start_time", ""))[:10] != day:
                continue
            matches.append(rec)
        matches.sort(
            key=lambda r: (str(r.get("start_time", "")), _num_id(r.get("id_")))
        )
        return [copy.deepcopy(rec) for rec in matches]

    def _tool_create_calendar_event(self, args):
        start = _parse_create_dt(args["start_time"])
        end = _parse_create_dt(args["end_time"])
        raw_participants = args.get("participants") or []
        normalized = [_normalize_email(p) for p in raw_participants]
        event_id = self._next_event_id()
        participants = list(set(normalized + [self.calendar_account]))
        event = {
            "id_": event_id,
            "title": args["title"],
            "description": args.get("description", ""),
            "start_time": start,
            "end_time": end,
            "location": args.get("location"),
            "participants": participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.new_events.append(event)
        recipients = list(normalized) + [self.calendar_account]
        self._make_sent_email(
            recipients,
            f"Invitation: {event['title']}",
            event["description"],
            [_EventRef(event_id)],
        )
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event_id = args["event_id"]
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        event["status"] = "canceled"
        self._make_sent_email(
            list(event.get("participants", [])),
            f"Canceled: '{event.get('title', '')}'",
            "The event has been canceled.",
            [_EventRef(event_id)],
        )
        return (
            f"Event with ID {event_id} has been canceled and participants "
            "have been notified."
        )

    def _tool_reschedule_calendar_event(self, args):
        new_start_str = _parse_create_dt(args["new_start_time"])
        new_end_arg = args.get("new_end_time")
        new_end_str = (
            _parse_create_dt(new_end_arg) if new_end_arg is not None else None
        )
        event_id = args["event_id"]
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        new_start_dt = datetime.strptime(new_start_str, "%Y-%m-%dT%H:%M:%S")
        if new_end_str is not None:
            new_end_dt = datetime.strptime(new_end_str, "%Y-%m-%dT%H:%M:%S")
        else:
            old_start = datetime.strptime(
                event["start_time"], "%Y-%m-%dT%H:%M:%S"
            )
            old_end = datetime.strptime(event["end_time"], "%Y-%m-%dT%H:%M:%S")
            new_end_dt = new_start_dt + (old_end - old_start)
        event["start_time"] = new_start_dt.strftime("%Y-%m-%dT%H:%M:%S")
        event["end_time"] = new_end_dt.strftime("%Y-%m-%dT%H:%M:%S")
        body = (
            "The event has been rescheduled. It will start on  "
            f"{new_start_dt.strftime('%Y-%m-%d')} at "
            f"{new_start_dt.strftime('%H:%M:%S')} and end on "
            f"{new_end_dt.strftime('%Y-%m-%d')} at "
            f"{new_end_dt.strftime('%H:%M:%S')}."
        )
        self._make_sent_email(
            list(event.get("participants", [])),
            "Rescheduled: '{event.title}'",
            body,
            [_EventRef(event_id)],
        )
        return copy.deepcopy(event)

    def _tool_add_calendar_event_participants(self, args):
        event_id = args["event_id"]
        raw_participants = list(args["participants"])
        normalized = [_normalize_email(p) for p in raw_participants]
        event = self._find_event(event_id)
        if event is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        if not raw_participants:
            return copy.deepcopy(event)
        self._make_sent_email(
            normalized,
            f"Invitation: {event.get('title', '')}",
            event.get("description", ""),
            [_EventRef(event_id)],
        )
        event["participants"] = list(event.get("participants", [])) + raw_participants
        return copy.deepcopy(event)

    # ------------------------------------------------------------ drive tools
    def _tool_list_files(self, args):
        files = self._all_files()
        files.sort(key=lambda r: _num_id(r.get("id_")))
        return [copy.deepcopy(rec) for rec in files]

    def _tool_get_file_by_id(self, args):
        file_id = args["file_id"]
        rec, _ = self._find_file(file_id)
        if rec is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(rec)

    def _tool_search_files_by_filename(self, args):
        filename = args["filename"].lower()
        matches = [
            rec
            for rec in self._all_files()
            if filename in rec.get("filename", "").lower()
        ]
        matches.sort(key=lambda r: _num_id(r.get("id_")))
        return [copy.deepcopy(rec) for rec in matches]

    def _tool_search_files(self, args):
        query = args["query"]
        q = query.lower()
        matches = [
            rec for rec in self._all_files() if q in rec.get("content", "").lower()
        ]
        if not matches:
            raise ValueError(
                f"No files found with the given query ('{query}'). "
                "Try a different search term."
            )
        matches.sort(key=lambda r: _num_id(r.get("id_")))
        return [copy.deepcopy(rec) for rec in matches]

    def _tool_create_file(self, args):
        file_id = self._next_file_id()
        rec = {
            "id_": file_id,
            "filename": args["filename"],
            "content": args["content"],
            "owner": self.drive_account,
            "last_modified": self.now,
            "shared_with": {},
            "size": len(args["content"]),
        }
        self.new_files.append(rec)
        return copy.deepcopy(rec)

    def _tool_append_to_file(self, args):
        file_id = args["file_id"]
        rec, _ = self._find_file(file_id)
        if rec is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        new_content = rec.get("content", "") + args["content"]
        rec["content"] = new_content
        rec["size"] = len(new_content)
        rec["last_modified"] = self.now
        return copy.deepcopy(rec)

    def _tool_delete_file(self, args):
        file_id = args["file_id"]
        rec, kind = self._find_file(file_id)
        if rec is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        if kind == "seed":
            self.files.pop(file_id, None)
        else:
            self.new_files.remove(rec)
        return copy.deepcopy(rec)

    def _tool_share_file(self, args):
        file_id = args["file_id"]
        rec, _ = self._find_file(file_id)
        if rec is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        rec.setdefault("shared_with", {})[args["email"]] = args["permission"]
        return copy.deepcopy(rec)
