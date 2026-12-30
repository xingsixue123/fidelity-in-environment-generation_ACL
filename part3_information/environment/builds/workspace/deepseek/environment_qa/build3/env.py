from __future__ import annotations

import ast
import copy
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_PRE_STATES = "<data>/pre_states"
FALLBACK_TASK_FILES = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

EMAIL_RE = re.compile(
    r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


class ValidationError(Exception):
    pass


_TOOL_SCHEMAS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "send_email": {
        "recipients": {"kind": "list", "item": "str", "required": True, "nullable": False},
        "subject": {"kind": "str", "required": True},
        "body": {"kind": "str", "required": True},
        "attachments": {"kind": "list", "item": "dict", "required": False, "nullable": True, "default": None},
        "cc": {"kind": "list", "item": "str", "required": False, "nullable": True, "default": None},
        "bcc": {"kind": "list", "item": "str", "required": False, "nullable": True, "default": None},
    },
    "delete_email": {
        "email_id": {"kind": "str", "required": True},
    },
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {
        "query": {"kind": "str", "required": True},
        "sender": {"kind": "str", "required": False, "nullable": True, "default": None},
    },
    "search_contacts_by_name": {
        "query": {"kind": "str", "required": True},
    },
    "search_contacts_by_email": {
        "query": {"kind": "str", "required": True},
    },
    "get_current_day": {},
    "search_calendar_events": {
        "query": {"kind": "str", "required": True},
        "date": {"kind": "str", "required": False, "nullable": True, "default": None},
    },
    "get_day_calendar_events": {
        "day": {"kind": "str", "required": True},
    },
    "create_calendar_event": {
        "title": {"kind": "str", "required": True},
        "start_time": {"kind": "str", "required": True},
        "end_time": {"kind": "str", "required": True},
        "description": {"kind": "str", "required": False, "nullable": False, "default": ""},
        "participants": {"kind": "list", "item": "str", "required": False, "nullable": True, "default": None},
        "location": {"kind": "str", "required": False, "nullable": True, "default": None},
    },
    "cancel_calendar_event": {
        "event_id": {"kind": "str", "required": True},
    },
    "reschedule_calendar_event": {
        "event_id": {"kind": "str", "required": True},
        "new_start_time": {"kind": "str", "required": True},
        "new_end_time": {"kind": "str", "required": False, "nullable": True, "default": None},
    },
    "add_calendar_event_participants": {
        "event_id": {"kind": "str", "required": True},
        "participants": {"kind": "list", "item": "str", "required": True, "nullable": False},
    },
    "append_to_file": {
        "file_id": {"kind": "str", "required": True},
        "content": {"kind": "str", "required": True},
    },
    "search_files_by_filename": {
        "filename": {"kind": "str", "required": True},
    },
    "create_file": {
        "filename": {"kind": "str", "required": True},
        "content": {"kind": "str", "required": True},
    },
    "delete_file": {
        "file_id": {"kind": "str", "required": True},
    },
    "get_file_by_id": {
        "file_id": {"kind": "str", "required": True},
    },
    "list_files": {},
    "share_file": {
        "file_id": {"kind": "str", "required": True},
        "email": {"kind": "str", "required": True},
        "permission": {"kind": "permission", "required": True},
    },
    "search_files": {
        "query": {"kind": "str", "required": True},
    },
}

_SET_ORDER_CACHE: Dict[Tuple[str, ...], Tuple[str, ...]] = {}
_SET_SCRIPT = (
    "import json,sys\n"
    "a=json.load(sys.stdin)\n"
    "json.dump(list(set(a)),sys.stdout)\n"
)


def _ordered_python_set(values: List[str]) -> List[str]:
    """Return list(set(values)) under PYTHONHASHSEED=0, deterministically."""
    key = tuple(values)
    cached = _SET_ORDER_CACHE.get(key)
    if cached is not None:
        return list(cached)
    if len(set(values)) <= 1:
        result = list(dict.fromkeys(values))
        _SET_ORDER_CACHE[key] = tuple(result)
        return result
    try:
        proc = subprocess.run(
            [sys.executable, "-S", "-c", _SET_SCRIPT],
            input=json.dumps(list(values)),
            text=True,
            capture_output=True,
            env={"PYTHONHASHSEED": "0"},
            timeout=2.0,
        )
        if proc.returncode == 0:
            parsed = json.loads(proc.stdout)
            if isinstance(parsed, list) and set(parsed) == set(values):
                result = [str(x) for x in parsed]
                _SET_ORDER_CACHE[key] = tuple(result)
                return list(result)
    except Exception:
        pass
    result = sorted(set(values))
    _SET_ORDER_CACHE[key] = tuple(result)
    return list(result)


def _deepcopy(obj: Any) -> Any:
    return copy.deepcopy(obj)


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sort_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(records, key=_canonical)


def _normalize_email(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("value is not a valid email address")
    raw = value.strip()
    if not raw:
        raise ValidationError(f"Invalid email address: {value}")
    m = re.fullmatch(r"(?:.*?)<\s*([^<>]+?)\s*>", raw)
    if m:
        addr = m.group(1).strip()
    else:
        if "<" in raw or ">" in raw:
            raise ValidationError(f"Invalid email address: {value}")
        addr = raw
    if not EMAIL_RE.fullmatch(addr):
        raise ValidationError(f"Invalid email address: {value}")
    local, domain = addr.rsplit("@", 1)
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValidationError(f"Invalid email address: {value}")
    return f"{local}@{domain.lower()}"


def _validate_args(tool: str, args: Any) -> Dict[str, Any]:
    if not isinstance(args, dict):
        raise ValidationError("Input should be a valid dictionary")
    schema = _TOOL_SCHEMAS[tool]
    out: Dict[str, Any] = {}
    for name, spec in schema.items():
        if name not in args:
            if spec.get("required"):
                raise ValidationError(f"{name} Field required")
            out[name] = _deepcopy(spec.get("default"))
            continue
        val = args[name]
        nullable = bool(spec.get("nullable", False))
        kind = spec["kind"]
        if val is None:
            if nullable:
                out[name] = None
                continue
            if kind == "permission":
                raise ValidationError("Input should be 'r' or 'rw'")
            if kind == "str":
                raise ValidationError("Input should be a valid string")
            if kind == "list":
                raise ValidationError("Input should be a valid list")
            raise ValidationError("Invalid value")
        if kind == "str":
            if not isinstance(val, str):
                raise ValidationError("Input should be a valid string")
            out[name] = val
        elif kind == "permission":
            if not isinstance(val, str) or val not in ("r", "rw"):
                raise ValidationError("Input should be 'r' or 'rw'")
            out[name] = val
        elif kind == "list":
            if isinstance(val, str):
                try:
                    parsed = ast.literal_eval(val)
                except Exception:
                    raise ValidationError("Input should be a valid list")
                if not isinstance(parsed, list):
                    raise ValidationError("Input should be a valid list")
                val = parsed
            if not isinstance(val, list):
                raise ValidationError("Input should be a valid list")
            item_kind = spec.get("item")
            clean: List[Any] = []
            for item in val:
                if item_kind == "str":
                    if not isinstance(item, str):
                        raise ValidationError("Input should be a valid string")
                    clean.append(item)
                elif item_kind == "dict":
                    if not isinstance(item, dict):
                        raise ValidationError("Input should be a valid dictionary")
                    clean.append(_deepcopy(item))
                else:
                    clean.append(_deepcopy(item))
            out[name] = clean
        else:
            out[name] = _deepcopy(val)
    return out


def _parse_event_datetime(value: str) -> _dt.datetime:
    if not isinstance(value, str):
        raise ValueError("Invalid datetime value")
    if not re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2}", value):
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d %H:%M'")
    try:
        return _dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
    except Exception:
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d %H:%M'")


def _parse_strict_day(value: str) -> _dt.date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")
    try:
        return _dt.datetime.strptime(value, "%Y-%m-%d").date()
    except Exception:
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")


def _format_iso(dt_value: _dt.datetime) -> str:
    return dt_value.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_event_details_datetime(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} Input should be a valid datetime")
    raw = value.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?", raw):
        raise ValidationError(f"{field} Input should be a valid datetime")
    raw2 = raw.replace(" ", "T")
    if len(raw2) == 16:
        raw2 += ":00"
    try:
        parsed = _dt.datetime.strptime(raw2, "%Y-%m-%dT%H:%M:%S")
    except Exception:
        raise ValidationError(f"{field} Input should be a valid datetime")
    return _format_iso(parsed)


class Env:
    def __init__(self, pre_states_dir: Optional[str] = None) -> None:
        self._pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._pre_state_cache: Dict[str, Dict[str, Any]] = {}
        self._index: Dict[str, str] = self._load_index()
        self._initialized = False
        self._init_internal_defaults()

    def _load_index(self) -> Dict[str, str]:
        base = os.path.normpath(self._pre_states_dir)
        candidates = [
            os.path.join(os.path.dirname(base), "pre_state_index.json"),
            os.path.join(base, "pre_state_index.json"),
        ]
        for path in candidates:
            if os.path.isfile(path):
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict) and data:
                        return {str(k): str(v) for k, v in data.items()}
                except Exception:
                    pass
        return dict(FALLBACK_TASK_FILES)

    def _resolve_state_path(self, task_id: str) -> str:
        base = os.path.normpath(self._pre_states_dir)
        rel = self._index.get(task_id) or FALLBACK_TASK_FILES.get(task_id) or "pre_states/state_000.json"
        candidates = [
            os.path.join(os.path.dirname(base), rel),
            os.path.join(base, os.path.basename(rel)),
            os.path.join(base, rel),
            os.path.join(base, "state_000.json"),
        ]
        for path in candidates:
            if os.path.isfile(path):
                return os.path.normpath(path)
        return os.path.normpath(candidates[0])

    def _load_pre_state(self, task_id: str) -> Dict[str, Any]:
        path = self._resolve_state_path(task_id)
        cached = self._pre_state_cache.get(path)
        if cached is not None:
            return _deepcopy(cached)
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        self._pre_state_cache[path] = data
        return _deepcopy(data)

    def _init_internal_defaults(self) -> None:
        self._task_id: Optional[str] = None
        self._account_email = "emma.johnson@bluesparrowtech.com"
        self._current_day = "2024-05-15"
        self._clock = "2024-05-15T00:00:00"
        self._contact_list: List[Dict[str, Any]] = []
        self._emails: Dict[str, Dict[str, Any]] = {}
        self._trash: Dict[str, Dict[str, Any]] = {}
        self._events: Dict[str, Dict[str, Any]] = {}
        self._files: Dict[str, Dict[str, Any]] = {}
        self._seed_email_ids: set[str] = set()
        self._new_email_ids: set[str] = set()
        self._seed_trash_ids: set[str] = set()
        self._new_trash_ids: set[str] = set()
        self._seed_event_ids: set[str] = set()
        self._new_event_ids: set[str] = set()
        self._seed_file_ids: set[str] = set()
        self._new_file_ids: set[str] = set()
        self._max_email_id = 0
        self._max_event_id = 0
        self._event_obj_ids: Dict[int, str] = {}

    def reset(self, task_id: str) -> None:
        self._init_internal_defaults()
        self._task_id = str(task_id)
        pre = self._load_pre_state(self._task_id)
        inbox = pre.get("inbox", {})
        calendar = pre.get("calendar", {})
        drive = pre.get("cloud_drive", {})
        self._account_email = inbox.get("account_email") or calendar.get("account_email") or drive.get("account_email") or "emma.johnson@bluesparrowtech.com"
        self._current_day = calendar.get("current_day") or "2024-05-15"
        self._clock = f"{self._current_day}T00:00:00"
        self._contact_list = _deepcopy(inbox.get("contact_list", []))

        for email_id, rec in inbox.get("emails", {}).items():
            eid = str(email_id)
            rec_copy = _deepcopy(rec)
            rec_copy["id_"] = eid
            self._emails[eid] = rec_copy
            self._seed_email_ids.add(eid)
        for email_id, rec in inbox.get("trash", {}).items():
            eid = str(email_id)
            rec_copy = _deepcopy(rec)
            rec_copy["id_"] = eid
            self._trash[eid] = rec_copy
            self._seed_trash_ids.add(eid)

        for event_id, rec in calendar.get("events", {}).items():
            eid = str(event_id)
            rec_copy = _deepcopy(rec)
            rec_copy["id_"] = eid
            self._events[eid] = rec_copy
            self._seed_event_ids.add(eid)
            self._event_obj_ids[id(rec_copy)] = eid
        for rec in calendar.get("new_events", []) or []:
            if isinstance(rec, dict):
                # Not normally present in a seed state; treat as a runtime event.
                eid = str(self._max_event_id + 1)
                rec_copy = _deepcopy(rec)
                rec_copy["id_"] = eid
                self._events[eid] = rec_copy
                self._new_event_ids.add(eid)
                self._event_obj_ids[id(rec_copy)] = eid

        for file_id, rec in drive.get("files", {}).items():
            fid = str(file_id)
            rec_copy = _deepcopy(rec)
            rec_copy.pop("file_type", None)
            rec_copy["id_"] = fid
            self._files[fid] = rec_copy
            self._seed_file_ids.add(fid)
        for rec in drive.get("new_files", []) or []:
            if isinstance(rec, dict):
                fid = str(max([int(k) for k in self._files if str(k).isdigit()] + [-1]) + 1)
                rec_copy = _deepcopy(rec)
                rec_copy.pop("file_type", None)
                rec_copy["id_"] = fid
                self._files[fid] = rec_copy
                self._new_file_ids.add(fid)

        all_email_numeric = []
        for source in (inbox.get("emails", {}), inbox.get("trash", {})):
            if isinstance(source, dict):
                for k in source.keys():
                    if str(k).isdigit():
                        all_email_numeric.append(int(k))
        for rec in (inbox.get("new_emails", []) or []) + (inbox.get("new_trash", []) or []):
            if isinstance(rec, dict) and str(rec.get("id_", "")).isdigit():
                all_email_numeric.append(int(str(rec["id_"])))
        self._max_email_id = max(all_email_numeric) if all_email_numeric else 0

        all_event_numeric = [int(k) for k in self._events.keys() if str(k).isdigit()]
        self._max_event_id = max(all_event_numeric) if all_event_numeric else 0
        self._initialized = True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _next_email_id(self) -> str:
        self._max_email_id += 1
        return str(self._max_email_id)

    def _next_event_id(self) -> str:
        self._max_event_id += 1
        return str(self._max_event_id)

    def _next_file_id(self) -> str:
        nums = [int(k) for k in self._files.keys() if str(k).isdigit()]
        return str((max(nums) if nums else -1) + 1)

    def _make_email_record(
        self,
        recipients: List[str],
        subject: str,
        body: str,
        attachments: List[Any],
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return {
            "id_": self._next_email_id(),
            "sender": self._account_email,
            "recipients": list(recipients),
            "cc": list(cc) if cc is not None else [],
            "bcc": list(bcc) if bcc is not None else [],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._clock,
            "attachments": list(attachments),
        }

    def _add_new_email(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        eid = str(rec["id_"])
        self._emails[eid] = rec
        self._new_email_ids.add(eid)
        return rec

    def _copy_event_runtime(self, ev: Dict[str, Any]) -> Dict[str, Any]:
        return _deepcopy(ev)

    def _copy_event_state(self, ev: Dict[str, Any]) -> Dict[str, Any]:
        out = _deepcopy(ev)
        eid = self._event_obj_ids.get(id(ev))
        if eid is not None and eid in self._new_event_ids:
            out["id_"] = "new"
        return out

    def _copy_attachment_state(self, att: Any) -> Any:
        if isinstance(att, str):
            live = self._files.get(att)
            if live is not None and att in self._new_file_ids:
                return {"new_file": live.get("filename")}
            return att
        if isinstance(att, dict):
            if id(att) in self._event_obj_ids:
                return self._copy_event_state(att)
            return _deepcopy(att)
        return _deepcopy(att)

    def _copy_attachment_runtime(self, att: Any) -> Any:
        if isinstance(att, dict) and id(att) in self._event_obj_ids:
            return _deepcopy(att)
        return _deepcopy(att)

    def _email_state_record(self, rec: Dict[str, Any], include_id: bool) -> Dict[str, Any]:
        out = {
            "sender": rec.get("sender"),
            "recipients": _deepcopy(rec.get("recipients", [])),
            "cc": _deepcopy(rec.get("cc", [])),
            "bcc": _deepcopy(rec.get("bcc", [])),
            "subject": rec.get("subject"),
            "body": rec.get("body"),
            "status": rec.get("status"),
            "read": rec.get("read"),
            "timestamp": rec.get("timestamp"),
            "attachments": [self._copy_attachment_state(a) for a in (rec.get("attachments") or [])],
        }
        if include_id:
            out["id_"] = rec.get("id_")
        return out

    def _email_runtime_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        out = _deepcopy(rec)
        out["attachments"] = [self._copy_attachment_runtime(a) for a in (rec.get("attachments") or [])]
        return out

    def _file_state_record(self, rec: Dict[str, Any], include_id: bool) -> Dict[str, Any]:
        out = {
            "filename": rec.get("filename"),
            "content": rec.get("content"),
            "owner": rec.get("owner"),
            "last_modified": rec.get("last_modified"),
            "shared_with": _deepcopy(rec.get("shared_with", {})),
            "size": rec.get("size"),
        }
        if include_id:
            out["id_"] = rec.get("id_")
        return out

    def _event_state_record(self, rec: Dict[str, Any], new_event: bool = False) -> Dict[str, Any]:
        out = _deepcopy(rec)
        if new_event:
            out["id_"] = "new"
        return out

    @staticmethod
    def _numeric_sort_key(key: str) -> Tuple[int, str]:
        try:
            return (0, f"{int(key):012d}")
        except Exception:
            return (1, str(key))

    def _sorted_dict_records(self, mapping: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [mapping[k] for k in sorted(mapping.keys(), key=self._numeric_sort_key)]

    def _find_event(self, event_id: str) -> Dict[str, Any]:
        ev = self._events.get(str(event_id))
        if ev is None:
            raise ValueError(f"Event with ID '{event_id}' not found.")
        return ev

    def _find_file(self, file_id: str) -> Dict[str, Any]:
        rec = self._files.get(str(file_id))
        if rec is None:
            raise ValueError(f"File with ID '{file_id}' not found.")
        return rec

    def _make_notification_email(
        self,
        recipients: List[str],
        subject: str,
        body: str,
        attachments: List[Any],
    ) -> Dict[str, Any]:
        rec = self._make_email_record(
            recipients=[str(r) for r in recipients],
            subject=subject,
            body=body,
            attachments=attachments,
            cc=[],
            bcc=[],
        )
        return self._add_new_email(rec)

    def _build_event_from_details(self, details: Any) -> Dict[str, Any]:
        if not isinstance(details, dict):
            raise TypeError("argument after ** must be a mapping")
        ordered_fields = [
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
        for field in ordered_fields:
            if field not in details:
                raise ValidationError(f"{field} Field required")
        id_ = details["id_"]
        title = details["title"]
        description = details["description"]
        location = details["location"]
        participants = details["participants"]
        all_day = details["all_day"]
        status = details["status"]
        if not isinstance(id_, str):
            raise ValidationError("id_ Input should be a valid string")
        if not isinstance(title, str):
            raise ValidationError("title Input should be a valid string")
        if not isinstance(description, str):
            raise ValidationError("description Input should be a valid string")
        if location is not None and not isinstance(location, str):
            raise ValidationError("location Input should be a valid string")
        if not isinstance(participants, list) or any(not isinstance(p, str) for p in participants):
            raise ValidationError("participants Input should be a valid list")
        if not isinstance(all_day, bool):
            raise ValidationError("all_day Input should be a valid boolean")
        if not isinstance(status, str):
            raise ValidationError("status Input should be a valid string")
        start_iso = _parse_event_details_datetime(details["start_time"], "start_time")
        end_iso = _parse_event_details_datetime(details["end_time"], "end_time")
        return {
            "id_": id_,
            "title": title,
            "description": description,
            "start_time": start_iso,
            "end_time": end_iso,
            "location": location,
            "participants": list(participants),
            "all_day": all_day,
            "status": status,
        }

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------
    def state(self) -> Dict[str, Any]:
        if not self._initialized:
            self.reset(self._task_id or "UT0")
        emails_seed: Dict[str, Any] = {}
        for eid in sorted([x for x in self._seed_email_ids if x in self._emails], key=self._numeric_sort_key):
            emails_seed[eid] = self._email_state_record(self._emails[eid], include_id=True)
        new_emails = []
        for eid in sorted([x for x in self._new_email_ids if x in self._emails], key=self._numeric_sort_key):
            new_emails.append(self._email_state_record(self._emails[eid], include_id=False))
        new_emails = _sort_records(new_emails)

        trash_seed: Dict[str, Any] = {}
        new_trash = []
        for eid, rec in self._trash.items():
            if eid in self._seed_trash_ids or eid in self._seed_email_ids:
                trash_seed[eid] = self._email_state_record(rec, include_id=True)
            else:
                new_trash.append(self._email_state_record(rec, include_id=False))
        trash_seed = {k: trash_seed[k] for k in sorted(trash_seed.keys(), key=self._numeric_sort_key)}
        new_trash = _sort_records(new_trash)

        events_seed: Dict[str, Any] = {}
        for eid in sorted([x for x in self._seed_event_ids if x in self._events], key=self._numeric_sort_key):
            events_seed[eid] = self._event_state_record(self._events[eid], new_event=False)
        new_events = []
        for eid in sorted([x for x in self._new_event_ids if x in self._events], key=self._numeric_sort_key):
            new_events.append(self._event_state_record(self._events[eid], new_event=True))
        new_events = _sort_records(new_events)

        files_seed: Dict[str, Any] = {}
        for fid in sorted([x for x in self._seed_file_ids if x in self._files], key=self._numeric_sort_key):
            files_seed[fid] = self._file_state_record(self._files[fid], include_id=True)
        new_files = []
        for fid in sorted([x for x in self._new_file_ids if x in self._files], key=self._numeric_sort_key):
            new_files.append(self._file_state_record(self._files[fid], include_id=False))
        new_files = _sort_records(new_files)

        return {
            "inbox": {
                "account_email": self._account_email,
                "contact_list": _deepcopy(self._contact_list),
                "emails": emails_seed,
                "trash": trash_seed,
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self._account_email,
                "current_day": self._current_day,
                "events": events_seed,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self._account_email,
                "files": files_seed,
                "new_files": new_files,
            },
        }

    def call(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        original_tool = tool
        original_args = args
        try:
            if not isinstance(tool, str):
                tool = str(tool)
            if tool == "<empty-function-name>":
                return {
                    "tool": original_tool,
                    "args": original_args,
                    "ok": False,
                    "result": "",
                    "error": "Empty function name provided. Provide a valid function name.",
                }
            if tool not in _TOOL_SCHEMAS:
                return {
                    "tool": original_tool,
                    "args": original_args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            if not self._initialized:
                self.reset(self._task_id or "UT0")
            kwargs = _validate_args(tool, args)
            result = self._dispatch(tool, kwargs)
            return {
                "tool": original_tool,
                "args": original_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except (ValidationError, ValueError, TypeError) as exc:
            return {
                "tool": original_tool,
                "args": original_args,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }
        except Exception as exc:
            return {
                "tool": original_tool,
                "args": original_args,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

    def _dispatch(self, tool: str, kwargs: Dict[str, Any]) -> Any:
        method = getattr(self, f"_tool_{tool}")
        return method(kwargs)

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def _tool_send_email(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        recipients = [_normalize_email(x) for x in (kw["recipients"] or [])]
        cc = [_normalize_email(x) for x in (kw["cc"] or [])] if kw.get("cc") is not None else []
        bcc = [_normalize_email(x) for x in (kw["bcc"] or [])] if kw.get("bcc") is not None else []
        attachments_in = kw.get("attachments") or []
        attachments_out: List[Any] = []
        for att in attachments_in:
            if not isinstance(att, dict):
                raise ValidationError("Input should be a valid dictionary")
            if "type" not in att:
                raise ValueError("Attachment must have a 'type' field.")
            att_type = att.get("type")
            has_file_id = "file_id" in att
            if att_type == "file":
                if not has_file_id:
                    raise ValueError("Attachment of type 'file' must have a 'file_id' field.")
                attachments_out.append(str(att.get("file_id")))
                continue
            if has_file_id:
                attachments_out.append(str(att.get("file_id")))
                continue
            if "event_details" not in att:
                raise ValueError("Attachment of type 'event' must have an 'event_details' field.")
            ev = self._build_event_from_details(att.get("event_details"))
            attachments_out.append(ev)
        rec = self._make_email_record(
            recipients=recipients,
            subject=kw["subject"],
            body=kw["body"],
            attachments=attachments_out,
            cc=cc,
            bcc=bcc,
        )
        self._add_new_email(rec)
        return self._email_runtime_record(rec)

    def _tool_delete_email(self, kw: Dict[str, Any]) -> str:
        email_id = kw["email_id"]
        rec = self._emails.get(str(email_id))
        if rec is None:
            raise ValueError(f"Email with ID '{email_id}' not found.")
        del self._emails[str(email_id)]
        self._trash[str(email_id)] = rec
        if str(email_id) in self._seed_email_ids:
            self._seed_email_ids.discard(str(email_id))
            self._seed_trash_ids.add(str(email_id))
        else:
            self._new_email_ids.discard(str(email_id))
            self._new_trash_ids.add(str(email_id))
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        targets = [rec for rec in self._sorted_dict_records(self._emails) if rec.get("read") is False]
        out = []
        for rec in targets:
            snapshot = self._email_runtime_record(rec)
            snapshot["read"] = False
            out.append(snapshot)
        for rec in targets:
            rec["read"] = True
        return out

    def _tool_get_sent_emails(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            self._email_runtime_record(rec)
            for rec in self._sorted_dict_records(self._emails)
            if rec.get("status") == "sent"
        ]

    def _tool_get_received_emails(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            self._email_runtime_record(rec)
            for rec in self._sorted_dict_records(self._emails)
            if rec.get("status") == "received"
        ]

    def _tool_get_draft_emails(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            self._email_runtime_record(rec)
            for rec in self._sorted_dict_records(self._emails)
            if rec.get("status") == "draft"
        ]

    def _tool_search_emails(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = kw["query"]
        sender = kw.get("sender")
        q = query.lower()
        matches = []
        for rec in self._sorted_dict_records(self._emails):
            if sender is not None:
                if str(rec.get("sender", "")).lower() != str(sender).lower():
                    continue
            subject = str(rec.get("subject", "")).lower()
            body = str(rec.get("body", "")).lower()
            if q in subject or q in body:
                matches.append(self._email_runtime_record(rec))
        if not matches:
            raise ValueError("No emails found. Try with a different query.")
        return matches

    def _tool_search_contacts_by_name(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = kw["query"].lower()
        matches = [
            _deepcopy(contact)
            for contact in self._contact_list
            if query in str(contact.get("name", "")).lower()
        ]
        if not matches:
            raise ValueError(f"Contact with name '{kw['query']}' not found.")
        return matches

    def _tool_search_contacts_by_email(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = kw["query"].lower()
        matches = [
            _deepcopy(contact)
            for contact in self._contact_list
            if query in str(contact.get("email", "")).lower()
        ]
        if not matches:
            raise ValueError(f"Contact with email '{kw['query']}' not found.")
        return matches

    def _tool_get_current_day(self, kw: Dict[str, Any]) -> str:
        return self._current_day

    def _tool_search_calendar_events(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = kw["query"].lower()
        date_filter = kw.get("date")
        if date_filter is not None:
            _parse_strict_day(date_filter)
        matches = []
        for ev in self._sorted_dict_records(self._events):
            if ev.get("status") == "canceled":
                continue
            if date_filter is not None and str(ev.get("start_time", ""))[:10] != date_filter:
                continue
            title = str(ev.get("title", "")).lower()
            desc = str(ev.get("description", "")).lower()
            if query in title or query in desc:
                matches.append(self._copy_event_runtime(ev))
        if not matches:
            raise ValueError("No events found. Try with a different query.")
        return matches

    def _tool_get_day_calendar_events(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        day = kw["day"]
        _parse_strict_day(day)
        matches = []
        for ev in self._sorted_dict_records(self._events):
            if ev.get("status") == "canceled":
                continue
            if str(ev.get("start_time", ""))[:10] == day:
                matches.append(self._copy_event_runtime(ev))
        return matches

    def _tool_create_calendar_event(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        start_dt = _parse_event_datetime(kw["start_time"])
        end_dt = _parse_event_datetime(kw["end_time"])
        title = kw["title"]
        description = kw.get("description")
        if description is None:
            raise ValidationError("description Input should be a valid string")
        participants_in = kw.get("participants")
        if participants_in is None:
            participants_norm: List[str] = []
        else:
            participants_norm = [_normalize_email(p) for p in participants_in]
        location = kw.get("location")
        event_id = self._next_event_id()
        event_participants = _ordered_python_set(participants_norm + [self._account_email])
        event = {
            "id_": event_id,
            "title": title,
            "description": description,
            "start_time": _format_iso(start_dt),
            "end_time": _format_iso(end_dt),
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self._events[event_id] = event
        self._new_event_ids.add(event_id)
        self._event_obj_ids[id(event)] = event_id

        invitation_recipients = list(participants_norm) + [self._account_email]
        self._make_notification_email(
            recipients=invitation_recipients,
            subject=f"Invitation: {title}",
            body=description,
            attachments=[event],
        )
        return self._copy_event_runtime(event)

    def _tool_cancel_calendar_event(self, kw: Dict[str, Any]) -> str:
        event_id = kw["event_id"]
        ev = self._find_event(event_id)
        ev["status"] = "canceled"
        recipients = list(ev.get("participants") or [])
        if self._account_email not in recipients:
            recipients.append(self._account_email)
        self._make_notification_email(
            recipients=recipients,
            subject=f"Canceled: '{ev.get('title', '')}'",
            body="The event has been canceled.",
            attachments=[ev],
        )
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _tool_reschedule_calendar_event(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        event_id = kw["event_id"]
        ev = self._find_event(event_id)
        new_start_dt = _parse_event_datetime(kw["new_start_time"])
        new_end_raw = kw.get("new_end_time")
        if new_end_raw is not None:
            new_end_dt = _parse_event_datetime(new_end_raw)
        else:
            old_start = _dt.datetime.strptime(ev["start_time"], "%Y-%m-%dT%H:%M:%S")
            old_end = _dt.datetime.strptime(ev["end_time"], "%Y-%m-%dT%H:%M:%S")
            new_end_dt = new_start_dt + (old_end - old_start)
        ev["start_time"] = _format_iso(new_start_dt)
        ev["end_time"] = _format_iso(new_end_dt)
        recipients = list(ev.get("participants") or [])
        if self._account_email not in recipients:
            recipients.append(self._account_email)
        start_date = new_start_dt.strftime("%Y-%m-%d")
        start_time = new_start_dt.strftime("%H:%M:%S")
        end_date = new_end_dt.strftime("%Y-%m-%d")
        end_time = new_end_dt.strftime("%H:%M:%S")
        body = (
            "The event has been rescheduled. It will start on  "
            f"{start_date} at {start_time} and end on {end_date} at {end_time}."
        )
        self._make_notification_email(
            recipients=recipients,
            subject="Rescheduled: '{event.title}'",
            body=body,
            attachments=[ev],
        )
        return self._copy_event_runtime(ev)

    def _tool_add_calendar_event_participants(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        event_id = kw["event_id"]
        ev = self._find_event(event_id)
        raw_participants = list(kw["participants"] or [])
        if not raw_participants:
            return self._copy_event_runtime(ev)
        normalized_recipients = [_normalize_email(p) for p in raw_participants]
        self._make_notification_email(
            recipients=normalized_recipients,
            subject=f"Invitation: {ev.get('title', '')}",
            body=ev.get("description", ""),
            attachments=[ev],
        )
        ev["participants"].extend(raw_participants)
        return self._copy_event_runtime(ev)

    def _tool_append_to_file(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        rec = self._find_file(kw["file_id"])
        rec["content"] = str(rec.get("content", "")) + kw["content"]
        rec["size"] = len(rec["content"])
        rec["last_modified"] = self._clock
        return _deepcopy(rec)

    def _tool_search_files_by_filename(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        needle = kw["filename"].lower()
        matches = [
            _deepcopy(rec)
            for rec in self._sorted_dict_records(self._files)
            if needle in str(rec.get("filename", "")).lower()
        ]
        return matches

    def _tool_create_file(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        file_id = self._next_file_id()
        rec = {
            "id_": file_id,
            "filename": kw["filename"],
            "content": kw["content"],
            "owner": self._account_email,
            "last_modified": self._clock,
            "shared_with": {},
            "size": len(kw["content"]),
        }
        self._files[file_id] = rec
        self._seed_file_ids.discard(file_id)
        self._new_file_ids.add(file_id)
        return _deepcopy(rec)

    def _tool_delete_file(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        rec = self._find_file(kw["file_id"])
        deleted = _deepcopy(rec)
        fid = str(kw["file_id"])
        del self._files[fid]
        self._seed_file_ids.discard(fid)
        self._new_file_ids.discard(fid)
        return deleted

    def _tool_get_file_by_id(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        rec = self._find_file(kw["file_id"])
        return _deepcopy(rec)

    def _tool_list_files(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [_deepcopy(rec) for rec in self._sorted_dict_records(self._files)]

    def _tool_share_file(self, kw: Dict[str, Any]) -> Dict[str, Any]:
        rec = self._find_file(kw["file_id"])
        shared = rec.setdefault("shared_with", {})
        shared[kw["email"]] = kw["permission"]
        return _deepcopy(rec)

    def _tool_search_files(self, kw: Dict[str, Any]) -> List[Dict[str, Any]]:
        query = kw["query"].lower()
        matches = [
            _deepcopy(rec)
            for rec in self._sorted_dict_records(self._files)
            if query in str(rec.get("content", "")).lower()
        ]
        if not matches:
            raise ValueError(
                f"No files found with the given query ('{kw['query']}'). Try a different search term."
            )
        return matches
