"""Simulated office workspace (email inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    step = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python standard library only, deterministic: "now" is the calendar's ``current_day`` at 00:00:00.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Copy of pre_state_index.json (used when the index file cannot be read).
TASK_TO_FILE = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}


class ToolError(Exception):
    """A tool call that cannot be executed; reported as ok=False with this message."""


# --------------------------------------------------------------------------------------------
# Argument schemas (transcribed from tools.json).
# type codes: "str", "str?" (string or null), "list[str]", "list[str]?", "list[obj]?", "perm"
# --------------------------------------------------------------------------------------------
_REQ = object()  # marker: argument is required

TOOL_PARAMS: dict[str, dict[str, tuple[str, object]]] = {
    "send_email": {
        "recipients": ("list[str]", _REQ),
        "subject": ("str", _REQ),
        "body": ("str", _REQ),
        "attachments": ("list[obj]?", None),
        "cc": ("list[str]?", None),
        "bcc": ("list[str]?", None),
    },
    "delete_email": {"email_id": ("str", _REQ)},
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {"query": ("str", _REQ), "sender": ("str?", None)},
    "search_contacts_by_name": {"query": ("str", _REQ)},
    "search_contacts_by_email": {"query": ("str", _REQ)},
    "get_current_day": {},
    "search_calendar_events": {"query": ("str", _REQ), "date": ("str?", None)},
    "get_day_calendar_events": {"day": ("str", _REQ)},
    "create_calendar_event": {
        "title": ("str", _REQ),
        "start_time": ("str", _REQ),
        "end_time": ("str", _REQ),
        "description": ("str", ""),
        "participants": ("list[str]?", None),
        "location": ("str?", None),
    },
    "cancel_calendar_event": {"event_id": ("str", _REQ)},
    "reschedule_calendar_event": {
        "event_id": ("str", _REQ),
        "new_start_time": ("str", _REQ),
        "new_end_time": ("str?", None),
    },
    "add_calendar_event_participants": {"event_id": ("str", _REQ), "participants": ("list[str]", _REQ)},
    "append_to_file": {"file_id": ("str", _REQ), "content": ("str", _REQ)},
    "search_files_by_filename": {"filename": ("str", _REQ)},
    "create_file": {"filename": ("str", _REQ), "content": ("str", _REQ)},
    "delete_file": {"file_id": ("str", _REQ)},
    "get_file_by_id": {"file_id": ("str", _REQ)},
    "list_files": {},
    "share_file": {"file_id": ("str", _REQ), "email": ("str", _REQ), "permission": ("perm", _REQ)},
    "search_files": {"query": ("str", _REQ)},
}

_TYPE_TEXT = {
    "str": "a string",
    "str?": "a string or null",
    "list[str]": "a list of strings",
    "list[str]?": "a list of strings or null",
    "list[obj]?": "a list of objects or null",
    "perm": "one of 'r', 'rw'",
}


def _check_value(name: str, typ: str, value):
    nullable = typ.endswith("?")
    if value is None:
        if nullable:
            return None
        raise ToolError(f"Argument '{name}' must be {_TYPE_TEXT[typ]}, got null.")
    base = typ.rstrip("?")
    if base == "str":
        if not isinstance(value, str):
            raise ToolError(f"Argument '{name}' must be {_TYPE_TEXT[typ]}, got {type(value).__name__}.")
    elif base == "list[str]":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ToolError(f"Argument '{name}' must be {_TYPE_TEXT[typ]}.")
    elif base == "list[obj]":
        if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
            raise ToolError(f"Argument '{name}' must be {_TYPE_TEXT[typ]}.")
    elif base == "perm":
        if value not in ("r", "rw"):
            raise ToolError(f"Argument '{name}' must be {_TYPE_TEXT[typ]}, got {value!r}.")
    return value


def _validate_args(tool: str, args) -> dict:
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("Arguments must be a JSON object.")
    spec = TOOL_PARAMS[tool]
    unknown = [k for k in args if k not in spec]
    if unknown:
        allowed = ", ".join(spec) or "none"
        raise ToolError(f"Unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. Allowed: {allowed}.")
    out = {}
    for name, (typ, default) in spec.items():
        if name not in args:
            if default is _REQ:
                raise ToolError(f"Missing required argument '{name}' for {tool}.")
            out[name] = copy.deepcopy(default)
            continue
        out[name] = _check_value(name, typ, args[name])
    return out


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------
_ADDR_RE = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
                      r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$")
_NAME_ADDR_RE = re.compile(r'^\s*(?:"[^"]*"|[^<>"]*?)\s*<\s*([^<>\s]+)\s*>\s*$')


def normalize_address(raw: str) -> str:
    """Validate an email address; 'Name <addr>' yields 'addr'. Domain is lower-cased."""
    if not isinstance(raw, str):
        raise ToolError(f"{raw!r} is not a valid email address.")
    s = raw.strip()
    if len(s) > 320:
        raise ToolError(f"'{raw[:60]}...' is not a valid email address.")
    if "<" in s:
        m = _NAME_ADDR_RE.match(s)
        if m:
            s = m.group(1)
    if not _ADDR_RE.match(s):
        raise ToolError(f"'{raw}' is not a valid email address.")
    local, domain = s.rsplit("@", 1)
    return f"{local}@{domain.lower()}"


def _addr_key(raw: str) -> str:
    """Comparison key of a (possibly raw) participant string."""
    try:
        return normalize_address(raw).lower()
    except ToolError:
        return raw.strip().lower()


def _parse_dt(value: str, name: str) -> _dt.datetime:
    try:
        return _dt.datetime.strptime(value.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        raise ToolError(f"Argument '{name}' must be in format YYYY-MM-DD HH:MM, got {value!r}.") from None


def _parse_day(value: str, name: str) -> _dt.date:
    try:
        return _dt.datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"Argument '{name}' must be in format YYYY-MM-DD, got {value!r}.") from None


def _parse_iso(value) -> _dt.datetime:
    v = str(value).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(v, fmt)
        except ValueError:
            pass
    return _dt.datetime.fromisoformat(v)


def _iso(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _sort_key(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


def _id_order(key: str):
    return (0, int(key), "") if str(key).isdigit() else (1, 0, str(key))


# --------------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------------
class Env:
    def __init__(self) -> None:
        self._ready = False
        self._task_id: str | None = None

    # ---------------------------------------------------------------- loading
    @staticmethod
    def _pre_state_path(task_id: str) -> str:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        index = None
        index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
        for candidate in (index_path, os.path.join(pre_dir, "pre_state_index.json")):
            try:
                with open(candidate, encoding="utf-8") as fh:
                    index = json.load(fh)
                break
            except (OSError, ValueError):
                continue
        if not isinstance(index, dict) or task_id not in index:
            index = TASK_TO_FILE
        if task_id not in index:
            raise ValueError(f"Unknown task id {task_id!r}.")
        return os.path.join(pre_dir, os.path.basename(str(index[task_id])))

    def reset(self, task_id: str) -> None:
        tid = str(task_id).strip()
        if tid not in TASK_TO_FILE and tid.upper() in TASK_TO_FILE:
            tid = tid.upper()
        path = self._pre_state_path(tid)
        with open(path, encoding="utf-8") as fh:
            pre = json.load(fh)
        self._load(pre)
        self._task_id = tid

    def _load(self, pre: dict) -> None:
        inbox, cal, drive = pre["inbox"], pre["calendar"], pre["cloud_drive"]
        self._inbox_account = inbox["account_email"]
        self._contacts = copy.deepcopy(inbox.get("contact_list", []))
        self._cal_account = cal["account_email"]
        self._current_day = _dt.date.fromisoformat(cal["current_day"])
        self._now = _dt.datetime.combine(self._current_day, _dt.time(0, 0))
        self._drive_account = drive["account_email"]

        self._seed_email_ids = set(inbox.get("emails", {})) | set(inbox.get("trash", {}))
        self._emails = {k: self._internal_email(v) for k, v in inbox.get("emails", {}).items()}
        self._trash = {k: self._internal_email(v) for k, v in inbox.get("trash", {}).items()}
        # objects already created before the snapshot (normally none) are kept as such
        self._preexisting_new_emails = [copy.deepcopy(e) for e in inbox.get("new_emails", [])]
        self._preexisting_new_trash = [copy.deepcopy(e) for e in inbox.get("new_trash", [])]

        self._seed_event_ids = set(cal.get("events", {}))
        self._events = copy.deepcopy(cal.get("events", {}))
        self._preexisting_new_events = [copy.deepcopy(e) for e in cal.get("new_events", [])]

        self._seed_file_ids = set(drive.get("files", {}))
        self._files = copy.deepcopy(drive.get("files", {}))
        self._preexisting_new_files = [copy.deepcopy(f) for f in drive.get("new_files", [])]
        self._created_file_names: dict[str, str] = {}

        def _max_id(keys):
            return max((int(k) for k in keys if str(k).isdigit()), default=-1)

        self._next_email = _max_id(self._seed_email_ids) + 1
        self._next_event = _max_id(self._seed_event_ids) + 1
        self._next_file = _max_id(self._seed_file_ids) + 1
        self._ready = True

    def _internal_email(self, e: dict) -> dict:
        d = copy.deepcopy(e)
        atts = []
        for a in d.get("attachments") or []:
            if isinstance(a, str):
                atts.append({"_ref": "file", "id": a})
            else:
                atts.append({"_ref": "raw", "value": a})
        d["attachments"] = atts
        for key in ("cc", "bcc", "recipients"):
            if d.get(key) is None:
                d[key] = []
        return d

    # ---------------------------------------------------------------- views
    def _event_view(self, ev: dict, for_state: bool) -> dict:
        d = copy.deepcopy(ev)
        if for_state and d.get("id_") not in self._seed_event_ids:
            d["id_"] = "new"
        return d

    def _file_view(self, f: dict, for_state: bool) -> dict:
        d = copy.deepcopy(f)
        if for_state and d.get("id_") not in self._seed_file_ids:
            d.pop("id_", None)
        return d

    def _att_view(self, a: dict, for_state: bool):
        kind = a.get("_ref")
        if kind == "file":
            fid = a["id"]
            if for_state and fid not in self._seed_file_ids and fid in self._created_file_names:
                return {"new_file": self._created_file_names[fid]}
            return fid
        if kind == "event":
            ev = self._events.get(a["id"])
            if ev is None:
                return {"id_": a["id"]}
            return self._event_view(ev, for_state)
        return copy.deepcopy(a.get("value"))

    def _email_view(self, e: dict, for_state: bool) -> dict:
        d = {k: copy.deepcopy(v) for k, v in e.items() if k != "attachments"}
        d["attachments"] = [self._att_view(a, for_state) for a in e.get("attachments", [])]
        if for_state and d.get("id_") not in self._seed_email_ids:
            d.pop("id_", None)
        return d

    def state(self) -> dict:
        if not self._ready:
            return {}
        emails, new_emails, trash, new_trash = {}, list(self._preexisting_new_emails), {}, list(
            self._preexisting_new_trash)
        for k, e in self._emails.items():
            if k in self._seed_email_ids:
                emails[k] = self._email_view(e, True)
            else:
                new_emails.append(self._email_view(e, True))
        for k, e in self._trash.items():
            if k in self._seed_email_ids:
                trash[k] = self._email_view(e, True)
            else:
                new_trash.append(self._email_view(e, True))
        events, new_events = {}, list(self._preexisting_new_events)
        for k, ev in self._events.items():
            if k in self._seed_event_ids:
                events[k] = self._event_view(ev, True)
            else:
                new_events.append(self._event_view(ev, True))
        files, new_files = {}, list(self._preexisting_new_files)
        for k, f in self._files.items():
            if k in self._seed_file_ids:
                files[k] = self._file_view(f, True)
            else:
                new_files.append(self._file_view(f, True))
        return {
            "calendar": {
                "account_email": self._cal_account,
                "current_day": self._current_day.isoformat(),
                "events": events,
                "new_events": sorted(new_events, key=_sort_key),
            },
            "cloud_drive": {
                "account_email": self._drive_account,
                "files": files,
                "new_files": sorted(new_files, key=_sort_key),
            },
            "inbox": {
                "account_email": self._inbox_account,
                "contact_list": copy.deepcopy(self._contacts),
                "emails": emails,
                "new_emails": sorted(new_emails, key=_sort_key),
                "new_trash": sorted(new_trash, key=_sort_key),
                "trash": trash,
            },
        }

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict) -> dict:
        try:
            echo = json.loads(json.dumps(args, default=str))
        except Exception:  # noqa: BLE001
            echo = str(args)
        out = {"tool": tool, "args": echo, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not self._ready:
                raise ToolError("The environment has not been reset; call reset(task_id) first.")
            kwargs = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            out["result"] = json.loads(json.dumps(result, default=str))
            out["ok"] = True
        except ToolError as exc:
            out["error"] = str(exc)
        except Exception as exc:  # never crash
            out["error"] = f"{type(exc).__name__}: {exc}"
        return out

    # ---------------------------------------------------------------- internal ops
    def _new_email_id(self) -> str:
        i = self._next_email
        self._next_email += 1
        return str(i)

    def _deliver(self, recipients, subject, body, attachments, cc=None, bcc=None) -> dict:
        eid = self._new_email_id()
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
            "timestamp": _iso(self._now),
            "attachments": attachments,
        }
        self._emails[eid] = email
        return email

    def _notify_addresses(self, participants) -> list[str]:
        out, seen = [], set()
        for p in participants:
            try:
                a = normalize_address(p)
            except ToolError:
                continue
            if a.lower() not in seen:
                seen.add(a.lower())
                out.append(a)
        return out

    def _get_event(self, event_id: str) -> dict:
        ev = self._events.get(event_id.strip())
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return ev

    def _get_file(self, file_id: str) -> dict:
        f = self._files.get(file_id.strip())
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    @staticmethod
    def _sorted_emails(emails):
        return sorted(emails, key=lambda e: _id_order(e.get("id_", "")))

    def _events_on(self, day: _dt.date) -> list[dict]:
        out = []
        for ev in self._events.values():
            if ev.get("status") == "canceled":
                continue
            try:
                start, end = _parse_iso(ev["start_time"]), _parse_iso(ev["end_time"])
            except Exception:  # noqa: BLE001
                continue
            last = end.date()
            if end > start and end.time() == _dt.time(0, 0):
                last = (end - _dt.timedelta(seconds=1)).date()
            if start.date() <= day <= max(last, start.date()):
                out.append(ev)
        return sorted(out, key=lambda e: (e["start_time"], _id_order(e["id_"])))

    # ---------------------------------------------------------------- email tools
    def _t_send_email(self, recipients, subject, body, attachments, cc, bcc):
        to = [normalize_address(r) for r in recipients]
        cc_ = [normalize_address(r) for r in (cc or [])]
        bcc_ = [normalize_address(r) for r in (bcc or [])]
        if not to:
            raise ToolError("At least one recipient is required.")
        parsed = []
        for att in attachments or []:
            if "file_id" in att or att.get("type") == "file":
                fid = att.get("file_id")
                if isinstance(fid, bool) or not isinstance(fid, (str, int)):
                    raise ToolError("Attachment of type 'file' must have a string field 'file_id'.")
                fid = str(fid).strip()
                if fid not in self._files:
                    raise ToolError(f"File with ID '{fid}' not found; cannot attach it.")
                parsed.append({"_ref": "file", "id": fid})
            elif "event_details" in att or att.get("type") == "event":
                det = att.get("event_details")
                if not isinstance(det, dict):
                    raise ToolError("Attachment of type 'event' must have an object field 'event_details'.")
                ref_id = det.get("id_")
                if isinstance(ref_id, (str, int)) and str(ref_id) in self._events:
                    parsed.append({"_ref": "event", "id": str(ref_id)})
                    continue
                for key in ("title", "start_time", "end_time"):
                    if not isinstance(det.get(key), str):
                        raise ToolError(f"Event attachment is missing the string field '{key}'.")
                try:
                    st, en = _parse_iso(det["start_time"]), _parse_iso(det["end_time"])
                except Exception:  # noqa: BLE001
                    raise ToolError("Event attachment start_time/end_time must be ISO date-times.") from None
                parts = det.get("participants") or []
                if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
                    raise ToolError("Event attachment 'participants' must be a list of email addresses.")
                value = {
                    "id_": str(ref_id) if ref_id is not None else None,
                    "title": det["title"],
                    "description": det.get("description") if isinstance(det.get("description"), str) else "",
                    "start_time": _iso(st),
                    "end_time": _iso(en),
                    "location": det.get("location") if isinstance(det.get("location"), str) else None,
                    "participants": [normalize_address(p) for p in parts],
                    "all_day": bool(det.get("all_day", False)),
                    "status": det.get("status") if det.get("status") in ("confirmed", "canceled") else "confirmed",
                }
                parsed.append({"_ref": "raw", "value": value})
            else:
                raise ToolError("Each attachment needs either 'type': 'file' with 'file_id', "
                                "or 'type': 'event' with 'event_details'.")
        email = self._deliver(to, subject, body, parsed, cc_, bcc_)
        return self._email_view(email, False)

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self._emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self._trash[eid] = self._emails.pop(eid)
        return f"Email with id {eid} deleted successfully."

    def _t_get_unread_emails(self):
        unread = self._sorted_emails(e for e in self._emails.values() if not e.get("read"))
        views = [self._email_view(e, False) for e in unread]
        for e in unread:
            e["read"] = True
        for v in views:
            v["read"] = True
        return views

    def _by_status(self, status):
        return [self._email_view(e, False)
                for e in self._sorted_emails(e for e in self._emails.values() if e.get("status") == status)]

    def _t_get_sent_emails(self):
        return self._by_status("sent")

    def _t_get_received_emails(self):
        return self._by_status("received")

    def _t_get_draft_emails(self):
        return self._by_status("draft")

    def _t_search_emails(self, query, sender):
        q = query.lower()
        pool = self._emails.values()
        if sender is not None and sender.strip():
            s = _addr_key(sender)
            pool = [e for e in pool if str(e.get("sender", "")).lower() == s]
        matches = [e for e in pool if q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()]
        if not matches:
            raise ToolError("No emails found. Try with a different query.")
        return [self._email_view(e, False) for e in self._sorted_emails(matches)]

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        matches = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("name", "")).lower()]
        if not matches:
            raise ToolError(f"Contact with name '{query}' not found.")
        return matches

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        matches = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("email", "")).lower()]
        if not matches:
            raise ToolError(f"Contact with email '{query}' not found.")
        return matches

    # ---------------------------------------------------------------- calendar tools
    def _t_get_current_day(self):
        return self._current_day.isoformat()

    def _t_search_calendar_events(self, query, date):
        q = query.lower()
        if date is not None:
            pool = self._events_on(_parse_day(date, "date"))
        else:
            pool = sorted((e for e in self._events.values() if e.get("status") != "canceled"),
                          key=lambda e: (e["start_time"], _id_order(e["id_"])))
        matches = [copy.deepcopy(e) for e in pool
                   if q in str(e.get("title", "")).lower() or q in str(e.get("description", "")).lower()]
        if not matches:
            raise ToolError("No events found. Try with a different query.")
        return matches

    def _t_get_day_calendar_events(self, day):
        return [copy.deepcopy(e) for e in self._events_on(_parse_day(day, "day"))]

    def _t_create_calendar_event(self, title, start_time, end_time, description, participants, location):
        if not title.strip():
            raise ToolError("Argument 'title' must not be empty.")
        start, end = _parse_dt(start_time, "start_time"), _parse_dt(end_time, "end_time")
        if end <= start:
            raise ToolError("end_time must be after start_time.")
        parts, seen = [], set()
        for p in participants or []:
            a = normalize_address(p)
            if a.lower() not in seen:
                seen.add(a.lower())
                parts.append(a)
        if self._cal_account.lower() not in seen:
            parts.append(self._cal_account)
        eid = str(self._next_event)
        self._next_event += 1
        event = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _iso(start),
            "end_time": _iso(end),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self._events[eid] = event
        self._deliver(list(parts), f"Invitation: {title}", description, [{"_ref": "event", "id": eid}])
        return copy.deepcopy(event)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._deliver(self._notify_addresses(ev.get("participants", [])), f"Canceled: '{ev['title']}'",
                      "The event has been canceled.", [{"_ref": "event", "id": ev["id_"]}])
        return f"Event with ID {ev['id_']} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled and cannot be rescheduled.")
        start = _parse_dt(new_start_time, "new_start_time")
        if new_end_time is not None:
            end = _parse_dt(new_end_time, "new_end_time")
        else:
            end = start + (_parse_iso(ev["end_time"]) - _parse_iso(ev["start_time"]))
        if end <= start:
            raise ToolError("The new end time must be after the new start time.")
        ev["start_time"], ev["end_time"] = _iso(start), _iso(end)
        body = (f"The event has been rescheduled. It will start on {start.date().isoformat()} at "
                f"{start.time().isoformat()} and end on {end.date().isoformat()} at {end.time().isoformat()}.")
        self._deliver(self._notify_addresses(ev.get("participants", [])), f"Rescheduled: '{ev['title']}'", body,
                      [{"_ref": "event", "id": ev["id_"]}])
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled; participants cannot be added.")
        if not participants:
            raise ToolError("Argument 'participants' must contain at least one email address.")
        for p in participants:
            normalize_address(p)  # validation only; the raw string is stored
        present = {_addr_key(p) for p in ev.get("participants", [])}
        added = []
        for p in participants:
            k = _addr_key(p)
            if k not in present:
                present.add(k)
                added.append(p)
        ev.setdefault("participants", []).extend(added)
        if added:
            body = (f"You have been added as a participant to the event '{ev['title']}', from "
                    f"{ev['start_time']} to {ev['end_time']}.")
            self._deliver(self._notify_addresses(added), f"You have been added to the event: {ev['title']}", body,
                          [{"_ref": "event", "id": ev["id_"]}])
        return copy.deepcopy(ev)

    # ---------------------------------------------------------------- drive tools
    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        if content == "":
            raise ToolError("Argument 'content' must not be empty.")
        f["content"] = f.get("content", "") + content
        f["size"] = len(f["content"])
        f["last_modified"] = _iso(self._now)
        return copy.deepcopy(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        return [copy.deepcopy(f) for k, f in sorted(self._files.items(), key=lambda kv: _id_order(kv[0]))
                if q in str(f.get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("Argument 'filename' must not be empty.")
        fid = str(self._next_file)
        self._next_file += 1
        f = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self._drive_account,
            "last_modified": _iso(self._now),
            "shared_with": {},
            "size": len(content),
        }
        self._files[fid] = f
        self._created_file_names[fid] = filename
        return copy.deepcopy(f)

    def _t_delete_file(self, file_id):
        key = file_id.strip()
        if key not in self._files:
            named = [k for k, f in self._files.items() if f.get("filename") == key]
            if len(named) == 1:
                key = named[0]
            elif len(named) > 1:
                raise ToolError(f"Several files are named '{file_id}' (IDs {', '.join(sorted(named, key=_id_order))});"
                                " pass the file ID instead.")
            else:
                raise ToolError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(self._files.pop(key))

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._get_file(file_id))

    def _t_list_files(self):
        return [copy.deepcopy(f) for _, f in sorted(self._files.items(), key=lambda kv: _id_order(kv[0]))]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        normalize_address(email)  # validation only; the raw string is stored
        f.setdefault("shared_with", {})[email] = permission
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.lower()
        matches = [copy.deepcopy(f) for _, f in sorted(self._files.items(), key=lambda kv: _id_order(kv[0]))
                   if q in str(f.get("content", "")).lower()]
        if not matches:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return matches
