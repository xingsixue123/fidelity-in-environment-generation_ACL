"""Simulated office workspace (email, calendar, cloud drive) for evaluation.

Implements the 24 tools defined by the task specification on top of the
canonical state format described in STATE_FORMAT.md.
"""

from __future__ import annotations

import copy
import json
import os
from datetime import datetime

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

FALLBACK_TASKS = [f"UT{i}" for i in range(40)]

TOOL_PARAMS = {
    "send_email": {
        "required": ["recipients", "subject", "body"],
        "defaults": {"attachments": None, "cc": None, "bcc": None},
        "params": {
            "recipients": "array_string",
            "subject": "string",
            "body": "string",
            "attachments": "nullable_array_objects",
            "cc": "nullable_array_string",
            "bcc": "nullable_array_string",
        },
    },
    "delete_email": {
        "required": ["email_id"],
        "defaults": {},
        "params": {"email_id": "string"},
    },
    "get_unread_emails": {"required": [], "defaults": {}, "params": {}},
    "get_sent_emails": {"required": [], "defaults": {}, "params": {}},
    "get_received_emails": {"required": [], "defaults": {}, "params": {}},
    "get_draft_emails": {"required": [], "defaults": {}, "params": {}},
    "search_emails": {
        "required": ["query"],
        "defaults": {"sender": None},
        "params": {"query": "string", "sender": "nullable_string"},
    },
    "search_contacts_by_name": {
        "required": ["query"],
        "defaults": {},
        "params": {"query": "string"},
    },
    "search_contacts_by_email": {
        "required": ["query"],
        "defaults": {},
        "params": {"query": "string"},
    },
    "get_current_day": {"required": [], "defaults": {}, "params": {}},
    "search_calendar_events": {
        "required": ["query"],
        "defaults": {"date": None},
        "params": {"query": "string", "date": "nullable_string"},
    },
    "get_day_calendar_events": {
        "required": ["day"],
        "defaults": {},
        "params": {"day": "string"},
    },
    "create_calendar_event": {
        "required": ["title", "start_time", "end_time"],
        "defaults": {"description": "", "participants": None, "location": None},
        "params": {
            "title": "string",
            "start_time": "string",
            "end_time": "string",
            "description": "string",
            "participants": "nullable_array_string",
            "location": "nullable_string",
        },
    },
    "cancel_calendar_event": {
        "required": ["event_id"],
        "defaults": {},
        "params": {"event_id": "string"},
    },
    "reschedule_calendar_event": {
        "required": ["event_id", "new_start_time"],
        "defaults": {"new_end_time": None},
        "params": {
            "event_id": "string",
            "new_start_time": "string",
            "new_end_time": "nullable_string",
        },
    },
    "add_calendar_event_participants": {
        "required": ["event_id", "participants"],
        "defaults": {},
        "params": {"event_id": "string", "participants": "array_string"},
    },
    "append_to_file": {
        "required": ["file_id", "content"],
        "defaults": {},
        "params": {"file_id": "string", "content": "string"},
    },
    "search_files_by_filename": {
        "required": ["filename"],
        "defaults": {},
        "params": {"filename": "string"},
    },
    "create_file": {
        "required": ["filename", "content"],
        "defaults": {},
        "params": {"filename": "string", "content": "string"},
    },
    "delete_file": {
        "required": ["file_id"],
        "defaults": {},
        "params": {"file_id": "string"},
    },
    "get_file_by_id": {
        "required": ["file_id"],
        "defaults": {},
        "params": {"file_id": "string"},
    },
    "list_files": {"required": [], "defaults": {}, "params": {}},
    "share_file": {
        "required": ["file_id", "email", "permission"],
        "defaults": {},
        "params": {
            "file_id": "string",
            "email": "string",
            "permission": "permission",
        },
    },
    "search_files": {
        "required": ["query"],
        "defaults": {},
        "params": {"query": "string"},
    },
}


def _check_type(value, kind):
    if kind == "string":
        return isinstance(value, str)
    if kind == "nullable_string":
        return value is None or isinstance(value, str)
    if kind == "array_string":
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    if kind == "nullable_array_string":
        return value is None or (
            isinstance(value, list) and all(isinstance(v, str) for v in value)
        )
    if kind == "nullable_array_objects":
        return value is None or (
            isinstance(value, list) and all(isinstance(v, dict) for v in value)
        )
    if kind == "permission":
        return isinstance(value, str) and value in ("r", "rw")
    return False


def _validate_call(tool, args):
    spec = TOOL_PARAMS.get(tool)
    if spec is None:
        return None, f"Invalid tool {tool} provided."
    if not isinstance(args, dict):
        return None, f"ValidationError: arguments for {tool} must be an object."
    for name in spec["required"]:
        if name not in args:
            return None, f"ValidationError: missing required argument '{name}'."
    clean = dict(spec["defaults"])
    for name, value in args.items():
        if name in spec["params"]:
            if not _check_type(value, spec["params"][name]):
                return None, (
                    f"ValidationError: argument '{name}' for {tool} has an "
                    f"invalid type or value."
                )
            clean[name] = value
    return clean, None


def _norm_email(addr):
    if not isinstance(addr, str):
        return addr
    addr = addr.strip()
    if "@" in addr:
        local, domain = addr.rsplit("@", 1)
        return f"{local}@{domain.lower()}"
    return addr


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_event_dt(value):
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def _email_time(dt):
    return dt.strftime("%Y-%m-%d at %H:%M:%S")


def _event_sort_key(event):
    return (
        event.get("start_time") or "",
        event.get("end_time") or "",
        str(event.get("id_") or ""),
    )


def _id_sort_key(value):
    try:
        return (0, int(value), "")
    except Exception:
        return (1, 0, str(value))


class Env:
    def __init__(self):
        self._loaded = False
        self._task_index = None
        self._pre_states_dir = None
        self._init_storage()

    def _init_storage(self):
        self.account_email = "emma.johnson@bluesparrowtech.com"
        self.current_day = "2024-05-15"
        self.now = "2024-05-15T00:00:00"
        self.contact_list = []
        self.events = {}
        self.event_created = set()
        self.files = {}
        self.file_created = set()
        self._created_file_names = {}
        self.emails = {}
        self.email_created = set()
        self.trash = {}
        self.trash_created = set()
        self.next_email_id = 0
        self.next_event_id = 0
        self.next_file_id = 0

    def _resolve_pre_states_dir(self):
        raw = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR
        raw = os.path.abspath(raw)
        if os.path.isdir(os.path.join(raw, "pre_states")):
            return os.path.join(raw, "pre_states")
        return raw

    def _load_index(self):
        if self._task_index is not None:
            return self._task_index
        d = self._resolve_pre_states_dir()
        candidates = [
            os.path.join(d, "pre_state_index.json"),
            os.path.join(os.path.dirname(d), "pre_state_index.json"),
        ]
        index = {}
        for cand in candidates:
            if os.path.isfile(cand):
                try:
                    with open(cand, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict):
                        index = data
                        break
                except Exception:
                    pass
        if not index:
            index = {tid: "pre_states/state_000.json" for tid in FALLBACK_TASKS}
        self._task_index = index
        self._pre_states_dir = d
        return index

    def _resolve_state_path(self, task_id):
        index = self._load_index()
        entry = index.get(task_id)
        d = self._pre_states_dir
        if entry is None:
            entry = "pre_states/state_000.json"
        entry_abs = entry if os.path.isabs(entry) else None
        if entry_abs and os.path.isfile(entry_abs):
            return entry_abs
        base_name = os.path.basename(entry)
        candidates = [
            os.path.join(os.path.dirname(d), entry),
            os.path.join(d, entry),
            os.path.join(d, base_name),
        ]
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        return candidates[-1]

    def reset(self, task_id: str) -> None:
        try:
            path = self._resolve_state_path(task_id)
            with open(path, "r", encoding="utf-8") as fh:
                pre = json.load(fh)
        except Exception:
            pre = {}
        self.load_pre_state(pre)

    def load_pre_state(self, pre: dict) -> None:
        self._init_storage()
        pre = copy.deepcopy(pre or {})
        cal = pre.get("calendar") or {}
        drive = pre.get("cloud_drive") or {}
        inbox = pre.get("inbox") or {}

        self.account_email = (
            cal.get("account_email")
            or drive.get("account_email")
            or inbox.get("account_email")
            or "emma.johnson@bluesparrowtech.com"
        )
        self.current_day = cal.get("current_day") or "2024-05-15"
        self.now = f"{str(self.current_day).split('T')[0]}T00:00:00"
        self.contact_list = copy.deepcopy(inbox.get("contact_list") or [])

        max_event_id = 0
        for eid, ev in (cal.get("events") or {}).items():
            ev = copy.deepcopy(ev)
            ev.setdefault("id_", str(eid))
            self.events[str(eid)] = ev
            try:
                max_event_id = max(max_event_id, int(eid))
            except Exception:
                pass
        for ev in cal.get("new_events") or []:
            ev = copy.deepcopy(ev)
            max_event_id += 1
            eid = str(max_event_id)
            ev["id_"] = eid
            self.events[eid] = ev
            self.event_created.add(eid)
        self.next_event_id = max_event_id + 1

        max_file_id = 0
        for fid, fobj in (drive.get("files") or {}).items():
            fobj = copy.deepcopy(fobj)
            fobj.setdefault("id_", str(fid))
            self.files[str(fid)] = fobj
            try:
                max_file_id = max(max_file_id, int(fid))
            except Exception:
                pass
        for fobj in drive.get("new_files") or []:
            fobj = copy.deepcopy(fobj)
            max_file_id += 1
            fid = str(max_file_id)
            fobj["id_"] = fid
            self.files[fid] = fobj
            self.file_created.add(fid)
            self._created_file_names[fid] = fobj.get("filename")
        self.next_file_id = max_file_id + 1

        max_email_id = 0
        for mid, msg in (inbox.get("emails") or {}).items():
            msg = copy.deepcopy(msg)
            msg.setdefault("id_", str(mid))
            self.emails[str(mid)] = msg
            try:
                max_email_id = max(max_email_id, int(mid))
            except Exception:
                pass
        for msg in inbox.get("new_emails") or []:
            msg = copy.deepcopy(msg)
            max_email_id += 1
            mid = str(max_email_id)
            msg["id_"] = mid
            self.emails[mid] = msg
            self.email_created.add(mid)
        for mid, msg in (inbox.get("trash") or {}).items():
            msg = copy.deepcopy(msg)
            msg.setdefault("id_", str(mid))
            self.trash[str(mid)] = msg
            try:
                max_email_id = max(max_email_id, int(mid))
            except Exception:
                pass
        for msg in inbox.get("new_trash") or []:
            msg = copy.deepcopy(msg)
            max_email_id += 1
            mid = str(max_email_id)
            msg["id_"] = mid
            self.trash[mid] = msg
            self.trash_created.add(mid)
        self.next_email_id = max_email_id + 1
        self._loaded = True

    def _serialize_attachment(self, att):
        if isinstance(att, str):
            if att in self.file_created or att in self._created_file_names:
                name = self._created_file_names.get(att)
                if name is None and att in self.files:
                    name = self.files[att].get("filename")
                if name is not None:
                    return {"new_file": name}
            return att
        if isinstance(att, dict):
            out = copy.deepcopy(att)
            eid = out.get("id_")
            if eid is not None and str(eid) in self.event_created:
                out["id_"] = "new"
            return out
        return copy.deepcopy(att)

    def _serialize_attachment_list(self, attachments):
        if not isinstance(attachments, list):
            return copy.deepcopy(attachments)
        return [self._serialize_attachment(a) for a in attachments]

    def _email_for_state(self, msg, include_id):
        out = {}
        for key in (
            "id_",
            "sender",
            "recipients",
            "cc",
            "bcc",
            "subject",
            "body",
            "status",
            "read",
            "timestamp",
            "attachments",
        ):
            if key == "id_" and not include_id:
                continue
            if key in msg:
                value = copy.deepcopy(msg[key])
                if key == "attachments":
                    value = self._serialize_attachment_list(value)
                out[key] = value
        return out

    def _file_for_state(self, fobj, include_id):
        out = {}
        for key in (
            "id_",
            "filename",
            "content",
            "owner",
            "last_modified",
            "shared_with",
            "size",
        ):
            if key == "id_" and not include_id:
                continue
            if key in fobj:
                out[key] = copy.deepcopy(fobj[key])
        return out

    def _event_for_state(self, ev, include_runtime_id):
        out = copy.deepcopy(ev)
        if not include_runtime_id:
            out["id_"] = "new"
        return out

    def state(self) -> dict:
        if not self._loaded:
            return {}

        event_dict = {}
        for eid in sorted(self.events.keys(), key=_id_sort_key):
            if eid not in self.event_created:
                event_dict[eid] = self._event_for_state(self.events[eid], True)
        new_events = [
            self._event_for_state(self.events[eid], False)
            for eid in self.event_created
            if eid in self.events
        ]
        new_events.sort(key=_canonical_json)

        file_dict = {}
        for fid in sorted(self.files.keys(), key=_id_sort_key):
            if fid not in self.file_created:
                file_dict[fid] = self._file_for_state(self.files[fid], True)
        new_files = [
            self._file_for_state(self.files[fid], False)
            for fid in self.file_created
            if fid in self.files
        ]
        new_files.sort(key=_canonical_json)

        email_dict = {}
        for mid in sorted(self.emails.keys(), key=_id_sort_key):
            if mid not in self.email_created:
                email_dict[mid] = self._email_for_state(self.emails[mid], True)
        new_emails = [
            self._email_for_state(self.emails[mid], False)
            for mid in self.email_created
            if mid in self.emails
        ]
        new_emails.sort(key=_canonical_json)

        trash_dict = {}
        for mid in sorted(self.trash.keys(), key=_id_sort_key):
            if mid not in self.trash_created:
                trash_dict[mid] = self._email_for_state(self.trash[mid], True)
        new_trash = [
            self._email_for_state(self.trash[mid], False)
            for mid in self.trash_created
            if mid in self.trash
        ]
        new_trash.sort(key=_canonical_json)

        return {
            "calendar": {
                "account_email": self.account_email,
                "current_day": self.current_day,
                "events": event_dict,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.account_email,
                "files": file_dict,
                "new_files": new_files,
            },
            "inbox": {
                "account_email": self.account_email,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": email_dict,
                "new_emails": new_emails,
                "new_trash": new_trash,
                "trash": trash_dict,
            },
        }

    def call(self, tool: str, args: dict) -> dict:
        tool_name = tool if isinstance(tool, str) else str(tool)
        try:
            clean, err = _validate_call(tool_name, args)
            if err is not None:
                return {
                    "tool": tool_name,
                    "args": copy.deepcopy(args) if isinstance(args, dict) else args,
                    "ok": False,
                    "result": "",
                    "error": err,
                }
            if not self._loaded:
                return {
                    "tool": tool_name,
                    "args": copy.deepcopy(args),
                    "ok": False,
                    "result": "",
                    "error": "ValueError: Environment not initialised. Call reset() first.",
                }
            handler = getattr(self, f"_tool_{tool_name}", None)
            if handler is None:
                return {
                    "tool": tool_name,
                    "args": copy.deepcopy(args),
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool_name} provided.",
                }
            try:
                result = handler(**clean)
            except ValueError as exc:
                return {
                    "tool": tool_name,
                    "args": copy.deepcopy(args),
                    "ok": False,
                    "result": "",
                    "error": f"ValueError: {exc}",
                }
            except Exception as exc:
                return {
                    "tool": tool_name,
                    "args": copy.deepcopy(args),
                    "ok": False,
                    "result": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            return {
                "tool": tool_name,
                "args": copy.deepcopy(args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            return {
                "tool": tool_name,
                "args": copy.deepcopy(args) if isinstance(args, dict) else args,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

    # -- internal helpers ---------------------------------------------------

    def _all_events(self):
        return list(self.events.values())

    def _find_event(self, event_id):
        return self.events.get(str(event_id))

    def _find_file(self, file_id):
        return self.files.get(str(file_id))

    def _create_email(self, recipients, subject, body, attachments=None,
                      cc=None, bcc=None):
        mid = str(self.next_email_id)
        self.next_email_id += 1
        msg = {
            "id_": mid,
            "sender": self.account_email,
            "recipients": list(recipients or []),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self.now,
            "attachments": copy.deepcopy(attachments or []),
        }
        self.emails[mid] = msg
        self.email_created.add(mid)
        return copy.deepcopy(msg)

    def _notify_event(self, event, recipients, subject, body):
        self._create_email(
            recipients=recipients,
            subject=subject,
            body=body,
            attachments=[copy.deepcopy(event)],
        )

    def _emails_in_order(self):
        return [
            self.emails[mid]
            for mid in sorted(self.emails.keys(), key=_id_sort_key)
        ]

    # -- email tools --------------------------------------------------------

    def _tool_send_email(self, recipients, subject, body, attachments=None,
                         cc=None, bcc=None):
        norm_recipients = [_norm_email(r) for r in recipients]
        norm_cc = [_norm_email(r) for r in (cc or [])]
        norm_bcc = [_norm_email(r) for r in (bcc or [])]
        att = []
        for item in (attachments or []):
            if isinstance(item, dict):
                if "file_id" in item and item.get("file_id") is not None:
                    att.append(str(item.get("file_id")))
                elif "event_details" in item and isinstance(
                    item.get("event_details"), dict
                ):
                    att.append(copy.deepcopy(item["event_details"]))
                else:
                    att.append(copy.deepcopy(item))
            else:
                att.append(copy.deepcopy(item))
        return self._create_email(
            recipients=norm_recipients,
            subject=subject,
            body=body,
            attachments=att,
            cc=norm_cc,
            bcc=norm_bcc,
        )

    def _tool_delete_email(self, email_id):
        mid = str(email_id)
        msg = self.emails.pop(mid, None)
        if msg is None:
            raise ValueError(f"Email with ID '{email_id}' not found.")
        self.trash[mid] = msg
        if mid in self.email_created:
            self.trash_created.add(mid)
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self):
        out = []
        for msg in self._emails_in_order():
            if msg.get("status") == "received" and not msg.get("read", False):
                msg["read"] = True
                out.append(copy.deepcopy(msg))
        return out

    def _tool_get_sent_emails(self):
        return [
            copy.deepcopy(m)
            for m in self._emails_in_order()
            if m.get("status") == "sent"
        ]

    def _tool_get_received_emails(self):
        return [
            copy.deepcopy(m)
            for m in self._emails_in_order()
            if m.get("status") == "received"
        ]

    def _tool_get_draft_emails(self):
        return [
            copy.deepcopy(m)
            for m in self._emails_in_order()
            if m.get("status") == "draft"
        ]

    def _tool_search_emails(self, query, sender=None):
        q = (query or "").lower()
        sender_norm = _norm_email(sender).lower() if sender else None
        results = []
        for msg in self._emails_in_order():
            if sender_norm is not None:
                if str(msg.get("sender", "")).lower() != sender_norm:
                    continue
            haystack = f"{msg.get('subject', '')}\n{msg.get('body', '')}".lower()
            if q and q not in haystack:
                continue
            results.append(copy.deepcopy(msg))
        return results

    def _tool_search_contacts_by_name(self, query):
        q = (query or "").lower()
        out = []
        for contact in self.contact_list:
            name = str(contact.get("name", "")).lower()
            if q == "" or q in name:
                out.append(copy.deepcopy(contact))
        return out

    def _tool_search_contacts_by_email(self, query):
        q = (query or "").lower()
        out = []
        for contact in self.contact_list:
            email = str(contact.get("email", "")).lower()
            if q == "" or q in email:
                out.append(copy.deepcopy(contact))
        return out

    # -- calendar tools -----------------------------------------------------

    def _tool_get_current_day(self):
        return self.current_day

    def _tool_search_calendar_events(self, query, date=None):
        q = (query or "").lower()
        if date is not None and date != "":
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                raise ValueError(
                    f"time data '{date}' does not match format '%Y-%m-%d'"
                )
        results = []
        for ev in self._all_events():
            if ev.get("status") == "canceled":
                continue
            haystack = f"{ev.get('title', '')}\n{ev.get('description', '')}".lower()
            if q and q not in haystack:
                continue
            if date:
                if str(ev.get("start_time", ""))[:10] != date:
                    continue
            results.append(copy.deepcopy(ev))
        if not results:
            raise ValueError("No events found. Try with a different query.")
        results.sort(key=_event_sort_key)
        return results

    def _tool_get_day_calendar_events(self, day):
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"time data '{day}' does not match format '%Y-%m-%d'"
            )
        results = []
        for ev in self._all_events():
            if ev.get("status") == "canceled":
                continue
            if str(ev.get("start_time", ""))[:10] == day:
                results.append(copy.deepcopy(ev))
        results.sort(key=_event_sort_key)
        return results

    def _tool_create_calendar_event(self, title, start_time, end_time,
                                    description="", participants=None,
                                    location=None):
        try:
            start_dt = _parse_event_dt(start_time)
        except ValueError:
            raise ValueError(
                f"time data '{start_time}' does not match format '%Y-%m-%d %H:%M'"
            )
        try:
            end_dt = _parse_event_dt(end_time)
        except ValueError:
            raise ValueError(
                f"time data '{end_time}' does not match format '%Y-%m-%d %H:%M'"
            )

        owner = _norm_email(self.account_email)
        event_participants = []
        seen = set()
        for p in (participants or []):
            np = _norm_email(p)
            key = str(np)
            if key not in seen:
                seen.add(key)
                event_participants.append(np)
        if owner not in seen:
            event_participants.append(owner)
            seen.add(owner)

        eid = str(self.next_event_id)
        self.next_event_id += 1
        ev = {
            "id_": eid,
            "title": title,
            "description": description if description is not None else "",
            "start_time": _iso(start_dt),
            "end_time": _iso(end_dt),
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self.event_created.add(eid)

        recipient_list = [_norm_email(p) for p in (participants or [])]
        recipient_list.append(owner)
        self._notify_event(
            ev,
            recipient_list,
            f"Invitation: {title}",
            ev["description"],
        )
        return copy.deepcopy(ev)

    def _tool_cancel_calendar_event(self, event_id):
        ev = self._find_event(event_id)
        if ev is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        ev["status"] = "canceled"
        self._notify_event(
            ev,
            list(ev.get("participants") or []),
            f"Canceled: '{ev.get('title', '')}'",
            "The event has been canceled.",
        )
        return (
            f"Event with ID {event_id} has been canceled and "
            "participants have been notified."
        )

    def _tool_reschedule_calendar_event(self, event_id, new_start_time,
                                        new_end_time=None):
        ev = self._find_event(event_id)
        if ev is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        try:
            new_start_dt = _parse_event_dt(new_start_time)
        except ValueError:
            raise ValueError(
                f"time data '{new_start_time}' does not match format '%Y-%m-%d %H:%M'"
            )
        if new_end_time is None:
            old_start = datetime.fromisoformat(str(ev.get("start_time")))
            old_end = datetime.fromisoformat(str(ev.get("end_time")))
            duration = old_end - old_start
            new_end_dt = new_start_dt + duration
        else:
            try:
                new_end_dt = _parse_event_dt(new_end_time)
            except ValueError:
                raise ValueError(
                    f"time data '{new_end_time}' does not match format '%Y-%m-%d %H:%M'"
                )
        ev["start_time"] = _iso(new_start_dt)
        ev["end_time"] = _iso(new_end_dt)
        body = (
            "The event has been rescheduled. It will start on  "
            f"{_email_time(new_start_dt)} and end on {_email_time(new_end_dt)}."
        )
        self._notify_event(
            ev,
            list(ev.get("participants") or []),
            "Rescheduled: '{event.title}'",
            body,
        )
        return copy.deepcopy(ev)

    def _tool_add_calendar_event_participants(self, event_id, participants):
        ev = self._find_event(event_id)
        if ev is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        existing = {str(p) for p in (ev.get("participants") or [])}
        newly_added = []
        for p in participants:
            np = _norm_email(p)
            if str(np) not in existing:
                existing.add(str(np))
                newly_added.append(np)
        if newly_added:
            ev.setdefault("participants", []).extend(newly_added)
            self._notify_event(
                ev,
                list(newly_added),
                f"Invitation: {ev.get('title', '')}",
                ev.get("description", ""),
            )
        return copy.deepcopy(ev)

    # -- cloud drive tools --------------------------------------------------

    def _tool_append_to_file(self, file_id, content):
        fobj = self._find_file(file_id)
        if fobj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        fobj["content"] = str(fobj.get("content", "")) + content
        fobj["size"] = len(fobj["content"])
        fobj["last_modified"] = self.now
        return copy.deepcopy(fobj)

    def _tool_search_files_by_filename(self, filename):
        q = (filename or "").lower()
        results = []
        for fid in sorted(self.files.keys(), key=_id_sort_key):
            fobj = self.files[fid]
            if q == "" or q in str(fobj.get("filename", "")).lower():
                results.append(copy.deepcopy(fobj))
        return results

    def _tool_create_file(self, filename, content):
        fid = str(self.next_file_id)
        self.next_file_id += 1
        fobj = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self.account_email,
            "last_modified": self.now,
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = fobj
        self.file_created.add(fid)
        self._created_file_names[fid] = filename
        return copy.deepcopy(fobj)

    def _tool_delete_file(self, file_id):
        fid = str(file_id)
        fobj = self.files.pop(fid, None)
        if fobj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(fobj)

    def _tool_get_file_by_id(self, file_id):
        fobj = self._find_file(file_id)
        if fobj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(fobj)

    def _tool_list_files(self):
        return [
            copy.deepcopy(self.files[fid])
            for fid in sorted(self.files.keys(), key=_id_sort_key)
        ]

    def _tool_share_file(self, file_id, email, permission):
        fobj = self._find_file(file_id)
        if fobj is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        fobj.setdefault("shared_with", {})[_norm_email(email)] = permission
        return copy.deepcopy(fobj)

    def _tool_search_files(self, query):
        q = (query or "").lower()
        results = []
        for fid in sorted(self.files.keys(), key=_id_sort_key):
            fobj = self.files[fid]
            if q in str(fobj.get("content", "")).lower():
                results.append(copy.deepcopy(fobj))
        if not results:
            raise ValueError(
                f"No files found with the given query ('{query}'). "
                "Try a different search term."
            )
        return results
