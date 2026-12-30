"""Simulated office workspace (inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    entry = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Python 3.12 standard library only.  Deterministic: "now" is taken from the state
(calendar.current_day at 00:00:00), never from the wall clock.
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

# task id -> pre-state file (copy of pre_state_index.json; the file one level above the
# pre-states directory is preferred when it exists).
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# --------------------------------------------------------------------------------------
# Argument schemas (transcribed from tools.json).  Each parameter: (type, required).
#   "str"           string
#   "str?"          string or null
#   "list[str]"     array of strings
#   "list[str]?"    array of strings or null
#   "list[obj]?"    array of objects or null
#   "perm"          one of "r", "rw"
# --------------------------------------------------------------------------------------
TOOL_PARAMS: dict[str, dict[str, tuple[str, bool]]] = {
    "send_email": {
        "recipients": ("list[str]", True),
        "subject": ("str", True),
        "body": ("str", True),
        "attachments": ("list[obj]?", False),
        "cc": ("list[str]?", False),
        "bcc": ("list[str]?", False),
    },
    "delete_email": {"email_id": ("str", True)},
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {"query": ("str", True), "sender": ("str?", False)},
    "search_contacts_by_name": {"query": ("str", True)},
    "search_contacts_by_email": {"query": ("str", True)},
    "get_current_day": {},
    "search_calendar_events": {"query": ("str", True), "date": ("str?", False)},
    "get_day_calendar_events": {"day": ("str", True)},
    "create_calendar_event": {
        "title": ("str", True),
        "start_time": ("str", True),
        "end_time": ("str", True),
        "description": ("str", False),
        "participants": ("list[str]?", False),
        "location": ("str?", False),
    },
    "cancel_calendar_event": {"event_id": ("str", True)},
    "reschedule_calendar_event": {
        "event_id": ("str", True),
        "new_start_time": ("str", True),
        "new_end_time": ("str?", False),
    },
    "add_calendar_event_participants": {
        "event_id": ("str", True),
        "participants": ("list[str]", True),
    },
    "append_to_file": {"file_id": ("str", True), "content": ("str", True)},
    "search_files_by_filename": {"filename": ("str", True)},
    "create_file": {"filename": ("str", True), "content": ("str", True)},
    "delete_file": {"file_id": ("str", True)},
    "get_file_by_id": {"file_id": ("str", True)},
    "list_files": {},
    "share_file": {
        "file_id": ("str", True),
        "email": ("str", True),
        "permission": ("perm", True),
    },
    "search_files": {"query": ("str", True)},
}

_EMAIL_RE = re.compile(r"^[^@\s,;<>()\[\]]+@[^@\s,;<>()\[\]]+\.[A-Za-z0-9-]{2,}$")

# Subjects of the notification emails sent automatically by calendar tools.
NOTIFY_INVITE = "Invitation: {title}"
NOTIFY_CANCEL = "Canceled: {title}"
NOTIFY_RESCHEDULE = "Rescheduled: {title}"


class ToolError(Exception):
    """Raised inside a tool implementation; becomes an ok=False trace entry."""


def _id_key(x: str):
    s = str(x)
    return (0, int(s), "") if s.isdigit() else (1, 0, s)


def _parse_datetime(value: str, field: str) -> _dt.datetime:
    v = value.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(v, fmt)
        except ValueError:
            pass
    raise ToolError(f"Invalid {field} '{value}'. It must be in the format YYYY-MM-DD HH:MM.")


def _parse_date(value: str, field: str) -> _dt.date:
    try:
        return _dt.datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"Invalid {field} '{value}'. It must be in the format YYYY-MM-DD.") from None


def _iso(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _check_address(addr: str, field: str) -> str:
    a = addr.strip()
    if not _EMAIL_RE.match(a):
        raise ToolError(f"Invalid email address '{addr}' in '{field}'.")
    return a


def _json_safe(x):
    try:
        return json.loads(json.dumps(x, default=str))
    except Exception:  # pragma: no cover - extremely defensive
        return str(x)


class Env:
    def __init__(self) -> None:
        self._loaded = False

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _task_file(self, task_id: str) -> str:
        d = self._pre_states_dir()
        index = dict(TASK_INDEX)
        idx_path = os.path.join(os.path.dirname(os.path.normpath(d)), "pre_state_index.json")
        try:
            with open(idx_path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                index.update({str(k): str(v) for k, v in loaded.items()})
        except Exception:
            pass
        if task_id not in index:
            raise ValueError(f"Unknown task id: {task_id!r}")
        return os.path.join(d, os.path.basename(index[task_id]))

    def reset(self, task_id: str) -> None:
        with open(self._task_file(task_id), encoding="utf-8") as fh:
            raw = json.load(fh)
        self._task_id = task_id
        inbox = raw.get("inbox", {})
        cal = raw.get("calendar", {})
        drive = raw.get("cloud_drive", {})

        self.account_email = inbox.get("account_email") or cal.get("account_email") or drive.get("account_email")
        self.inbox_account = inbox.get("account_email", self.account_email)
        self.cal_account = cal.get("account_email", self.account_email)
        self.drive_account = drive.get("account_email", self.account_email)
        self.contacts = copy.deepcopy(inbox.get("contact_list", []))
        self.current_day = str(cal.get("current_day"))
        self.now = _iso(_dt.datetime.strptime(self.current_day, "%Y-%m-%d"))

        self.emails: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in inbox.get("emails", {}).items()}
        self.trash: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in inbox.get("trash", {}).items()}
        self.events: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in cal.get("events", {}).items()}
        self.files: dict[str, dict] = {str(k): copy.deepcopy(v) for k, v in drive.get("files", {}).items()}
        for k, v in list(self.emails.items()) + list(self.trash.items()):
            v["id_"] = k
        for k, v in self.events.items():
            v["id_"] = k
        for k, v in self.files.items():
            v["id_"] = k

        self.orig_email_ids = set(self.emails) | set(self.trash)
        self.orig_event_ids = set(self.events)
        self.orig_file_ids = set(self.files)

        def _max_id(keys):
            nums = [int(k) for k in keys if str(k).isdigit()]
            return max(nums) if nums else -1

        self._next_email = _max_id(self.orig_email_ids) + 1
        self._next_event = _max_id(self.orig_event_ids) + 1
        self._next_file = _max_id(self.orig_file_ids) + 1
        self.new_event_ids: set[str] = set()
        self.new_file_names: dict[str, str] = {}

        # objects that a pre-state already lists as "new" (normally none)
        for e in inbox.get("new_emails", []) or []:
            self._store_new_email(copy.deepcopy(e))
        for e in inbox.get("new_trash", []) or []:
            em = self._store_new_email(copy.deepcopy(e))
            self.trash[em["id_"]] = self.emails.pop(em["id_"])
        for ev in cal.get("new_events", []) or []:
            ev = copy.deepcopy(ev)
            ev["id_"] = self._alloc_event_id()
            self.new_event_ids.add(ev["id_"])
            self.events[ev["id_"]] = ev
        for f in drive.get("new_files", []) or []:
            f = copy.deepcopy(f)
            f["id_"] = self._alloc_file_id()
            self.new_file_names[f["id_"]] = f.get("filename", "")
            self.files[f["id_"]] = f
        self._loaded = True

    def _alloc_email_id(self) -> str:
        i = str(self._next_email)
        self._next_email += 1
        return i

    def _alloc_event_id(self) -> str:
        i = str(self._next_event)
        self._next_event += 1
        return i

    def _alloc_file_id(self) -> str:
        i = str(self._next_file)
        self._next_file += 1
        return i

    def _store_new_email(self, email: dict) -> dict:
        email["id_"] = self._alloc_email_id()
        self.emails[email["id_"]] = email
        return email

    # ------------------------------------------------------------------ public API
    def call(self, tool, args) -> dict:
        entry = {"tool": tool, "args": _json_safe(args) if args is not None else {}, "ok": False, "result": "", "error": None}
        try:
            if not getattr(self, "_loaded", False):
                raise ToolError("The environment has not been initialised; call reset(task_id) first.")
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(f"Arguments for {tool} must be a JSON object.")
            clean = self._validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["ok"] = True
            entry["result"] = _json_safe(result)
            entry["error"] = None
        except ToolError as e:
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = f"Internal error while running {tool}: {type(e).__name__}: {e}"
        return entry

    def state(self) -> dict:
        try:
            return self._state()
        except Exception:
            return {}

    # ------------------------------------------------------------------ validation
    def _validate(self, tool: str, args: dict) -> dict:
        spec = TOOL_PARAMS[tool]
        # Arguments not declared in the schema are ignored (the schemas do not forbid additional properties).
        out = {}
        for name, (typ, required) in spec.items():
            if name not in args:
                if required:
                    raise ToolError(f"Missing required argument '{name}' for {tool}.")
                continue
            val = args[name]
            nullable = typ.endswith("?")
            base = typ.rstrip("?")
            if val is None:
                if nullable:
                    out[name] = None
                    continue
                raise ToolError(f"Argument '{name}' of {tool} must not be null.")
            if base == "str":
                if not isinstance(val, str):
                    raise ToolError(f"Argument '{name}' of {tool} must be a string.")
            elif base == "list[str]":
                if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                    raise ToolError(f"Argument '{name}' of {tool} must be a list of strings.")
            elif base == "list[obj]":
                if not isinstance(val, list) or not all(isinstance(x, dict) for x in val):
                    raise ToolError(f"Argument '{name}' of {tool} must be a list of objects.")
            elif base == "perm":
                if val not in ("r", "rw"):
                    raise ToolError(f"Argument '{name}' of {tool} must be one of 'r', 'rw'.")
            out[name] = copy.deepcopy(val)
        return out

    # ------------------------------------------------------------------ helpers
    def _send(self, recipients, subject, body, attachments=None, cc=None, bcc=None) -> dict:
        email = {
            "attachments": attachments or [],
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "read": True,
            "recipients": list(recipients),
            "sender": self.inbox_account,
            "status": "sent",
            "subject": subject,
            "timestamp": self.now,
        }
        return self._store_new_email(email)

    def _event_or_error(self, event_id: str) -> dict:
        ev = self.events.get(event_id.strip())
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return ev

    def _file_or_error(self, file_id: str) -> dict:
        f = self.files.get(file_id.strip())
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    @staticmethod
    def _ev_times(ev):
        try:
            s = _dt.datetime.fromisoformat(ev["start_time"])
            e = _dt.datetime.fromisoformat(ev["end_time"])
            return s, e
        except Exception:
            return None, None

    def _on_day(self, ev, day: _dt.date) -> bool:
        s, e = self._ev_times(ev)
        if s is None:
            return False
        ds = _dt.datetime.combine(day, _dt.time())
        de = ds + _dt.timedelta(days=1)
        return s < de and (e > ds or s >= ds)

    def _active_events(self):
        evs = [e for e in self.events.values() if e.get("status") != "canceled"]
        return sorted(evs, key=lambda e: (str(e.get("start_time")), _id_key(e.get("id_"))))

    def _participants(self, lst, field) -> list[str]:
        out: list[str] = []
        for p in lst or []:
            a = _check_address(p, field)
            if a.lower() not in [x.lower() for x in out]:
                out.append(a)
        return out

    # ------------------------------------------------------------------ inbox tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not recipients:
            raise ToolError("At least one recipient is required.")
        recipients = [_check_address(r, "recipients") for r in recipients]
        cc = [_check_address(r, "cc") for r in (cc or [])]
        bcc = [_check_address(r, "bcc") for r in (bcc or [])]
        parsed = []
        for att in attachments or []:
            typ = att.get("type")
            if typ is None:
                typ = "file" if "file_id" in att else ("event" if "event_details" in att else None)
            if typ == "file":
                fid = att.get("file_id")
                if isinstance(fid, int) and not isinstance(fid, bool):
                    fid = str(fid)
                if not isinstance(fid, str):
                    raise ToolError("An attachment of type 'file' needs a string field 'file_id'.")
                self._file_or_error(fid)
                parsed.append(fid.strip())
            elif typ == "event":
                det = att.get("event_details")
                if not isinstance(det, dict):
                    raise ToolError("An attachment of type 'event' needs an object field 'event_details'.")
                for key in ("title", "start_time", "end_time"):
                    if not isinstance(det.get(key), str):
                        raise ToolError(f"Event attachment is missing the string field '{key}'.")
                s = _parse_datetime(det["start_time"], "start_time")
                e = _parse_datetime(det["end_time"], "end_time")
                parts = det.get("participants") or []
                if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
                    raise ToolError("Event attachment 'participants' must be a list of email addresses.")
                loc = det.get("location")
                parsed.append(
                    {
                        "all_day": bool(det.get("all_day", False)),
                        "description": str(det.get("description") or ""),
                        "end_time": _iso(e),
                        "id_": str(det["id_"]) if det.get("id_") is not None else None,
                        "location": None if loc is None else str(loc),
                        "participants": list(parts),
                        "start_time": _iso(s),
                        "status": str(det.get("status") or "confirmed"),
                        "title": det["title"],
                    }
                )
            else:
                raise ToolError("Attachment 'type' must be either 'file' or 'event'.")
        email = self._send(recipients, subject, body, parsed, cc, bcc)
        return copy.deepcopy(email)

    def _t_delete_email(self, email_id):
        eid = email_id.strip()
        if eid not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self.trash[eid] = self.emails.pop(eid)
        return f"Email with id {eid} deleted successfully."

    def _sorted_emails(self, pred):
        return [copy.deepcopy(e) for k, e in sorted(self.emails.items(), key=lambda kv: _id_key(kv[0])) if pred(e)]

    def _t_get_unread_emails(self):
        res = self._sorted_emails(lambda e: not e.get("read", False))
        for r in res:
            self.emails[r["id_"]]["read"] = True
        return res

    def _t_get_sent_emails(self):
        return self._sorted_emails(lambda e: e.get("status") == "sent")

    def _t_get_received_emails(self):
        return self._sorted_emails(lambda e: e.get("status") == "received")

    def _t_get_draft_emails(self):
        return self._sorted_emails(lambda e: e.get("status") == "draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        s = sender.strip().lower() if sender else None

        def pred(e):
            snd = str(e.get("sender", "")).lower()
            if s is not None and (snd != s if "@" in s else s not in snd):
                return False
            return q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()

        res = self._sorted_emails(pred)
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("name", "")).lower()]
        if not res:
            raise ToolError(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("email", "")).lower()]
        if not res:
            raise ToolError(f"Contact with email '{query}' not found.")
        return res

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self.current_day

    def _t_search_calendar_events(self, query, date=None):
        q = query.lower()
        day = _parse_date(date, "date") if date is not None else None
        res = []
        for ev in self._active_events():
            if day is not None and not self._on_day(ev, day):
                continue
            if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower():
                res.append(copy.deepcopy(ev))
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _parse_date(day, "day")
        return [copy.deepcopy(ev) for ev in self._active_events() if self._on_day(ev, d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        if not title.strip():
            raise ToolError("The event title must not be empty.")
        s = _parse_datetime(start_time, "start_time")
        e = _parse_datetime(end_time, "end_time")
        if e < s:
            raise ToolError("The end time of the event must not be before its start time.")
        parts = self._participants(participants, "participants")
        if self.cal_account.lower() not in [p.lower() for p in parts]:
            parts.append(self.cal_account)
        ev = {
            "all_day": False,
            "description": description,
            "end_time": _iso(e),
            "id_": self._alloc_event_id(),
            "location": location,
            "participants": parts,
            "start_time": _iso(s),
            "status": "confirmed",
            "title": title,
        }
        self.events[ev["id_"]] = ev
        self.new_event_ids.add(ev["id_"])
        self._send(list(parts), NOTIFY_INVITE.format(title=title), description, [copy.deepcopy(ev)])
        return copy.deepcopy(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._event_or_error(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._send(
            list(ev.get("participants", [])),
            NOTIFY_CANCEL.format(title=ev.get("title", "")),
            "The event has been canceled.",
            [copy.deepcopy(ev)],
        )
        return f"Event with ID {ev['id_']} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._event_or_error(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled and cannot be rescheduled.")
        old_s, old_e = self._ev_times(ev)
        s = _parse_datetime(new_start_time, "new_start_time")
        if new_end_time is not None:
            e = _parse_datetime(new_end_time, "new_end_time")
            if e < s:
                raise ToolError("The new end time must not be before the new start time.")
        else:
            e = s + ((old_e - old_s) if old_s is not None else _dt.timedelta(0))
        ev["start_time"] = _iso(s)
        ev["end_time"] = _iso(e)
        body = (
            f"The event has been rescheduled. It will start on {s.date().isoformat()} at {s.strftime('%H:%M')} "
            f"and end on {e.date().isoformat()} at {e.strftime('%H:%M')}."
        )
        self._send(
            list(ev.get("participants", [])),
            NOTIFY_RESCHEDULE.format(title=ev.get("title", "")),
            body,
            [copy.deepcopy(ev)],
        )
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._event_or_error(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' is canceled; participants cannot be added.")
        if not participants:
            raise ToolError("The list of participants to add must not be empty.")
        parts = self._participants(participants, "participants")
        existing = [p.lower() for p in ev.get("participants", [])]
        added = [p for p in parts if p.lower() not in existing]
        ev.setdefault("participants", []).extend(added)
        if added:
            self._send(added, NOTIFY_INVITE.format(title=ev.get("title", "")), ev.get("description", ""), [copy.deepcopy(ev)])
        return copy.deepcopy(ev)

    # ------------------------------------------------------------------ drive tools
    def _t_append_to_file(self, file_id, content):
        f = self._file_or_error(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self.now
        return copy.deepcopy(f)

    def _sorted_files(self, pred):
        return [copy.deepcopy(f) for k, f in sorted(self.files.items(), key=lambda kv: _id_key(kv[0])) if pred(f)]

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        return self._sorted_files(lambda f: q in str(f.get("filename", "")).lower())

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("The filename must not be empty.")
        f = {
            "content": content,
            "filename": filename,
            "id_": self._alloc_file_id(),
            "last_modified": self.now,
            "owner": self.drive_account,
            "shared_with": {},
            "size": len(content),
        }
        self.files[f["id_"]] = f
        self.new_file_names[f["id_"]] = filename
        return copy.deepcopy(f)

    def _t_delete_file(self, file_id):
        fid = file_id.strip()
        if fid not in self.files:
            # The tool description speaks of "filename": accept an exact, unique filename too.
            matches = [k for k, f in self.files.items() if str(f.get("filename", "")) == fid]
            if len(matches) == 1:
                fid = matches[0]
            elif len(matches) > 1:
                raise ToolError(f"Several files are named '{file_id}'; please use the file ID.")
            else:
                raise ToolError(f"File with ID '{file_id}' not found.")
        return copy.deepcopy(self.files.pop(fid))

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._file_or_error(file_id))

    def _t_list_files(self):
        return self._sorted_files(lambda f: True)

    def _t_share_file(self, file_id, email, permission):
        f = self._file_or_error(file_id)
        addr = _check_address(email, "email")
        shared = f.setdefault("shared_with", {})
        for k in list(shared):
            if k.lower() == addr.lower():
                del shared[k]
        shared[addr] = permission
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = self._sorted_files(lambda f: q in str(f.get("content", "")).lower())
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return res

    # ------------------------------------------------------------------ snapshot
    def _rewrite_attachment(self, att):
        if isinstance(att, str):
            if att in self.new_file_names:
                return {"new_file": self.new_file_names[att]}
            return att
        if isinstance(att, dict):
            a = copy.deepcopy(att)
            if a.get("id_") is not None and str(a.get("id_")) in self.new_event_ids:
                a["id_"] = "new"
            return a
        return copy.deepcopy(att)

    def _email_out(self, e: dict, keep_id: bool) -> dict:
        out = copy.deepcopy(e)
        out["attachments"] = [self._rewrite_attachment(a) for a in e.get("attachments", []) or []]
        if not keep_id:
            out.pop("id_", None)
        return out

    @staticmethod
    def _sorted_by_content(items):
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))

    def _state(self) -> dict:
        emails = {k: self._email_out(e, True) for k, e in self.emails.items() if k in self.orig_email_ids}
        trash = {k: self._email_out(e, True) for k, e in self.trash.items() if k in self.orig_email_ids}
        new_emails = [self._email_out(e, False) for k, e in self.emails.items() if k not in self.orig_email_ids]
        new_trash = [self._email_out(e, False) for k, e in self.trash.items() if k not in self.orig_email_ids]
        events = {k: copy.deepcopy(v) for k, v in self.events.items() if k in self.orig_event_ids}
        new_events = []
        for k, v in self.events.items():
            if k not in self.orig_event_ids:
                ev = copy.deepcopy(v)
                ev["id_"] = "new"
                new_events.append(ev)
        files = {k: copy.deepcopy(v) for k, v in self.files.items() if k in self.orig_file_ids}
        new_files = []
        for k, v in self.files.items():
            if k not in self.orig_file_ids:
                f = copy.deepcopy(v)
                f.pop("id_", None)
                new_files.append(f)
        sk = lambda d: dict(sorted(d.items(), key=lambda kv: _id_key(kv[0])))  # noqa: E731
        st = {
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": sk(events),
                "new_events": self._sorted_by_content(new_events),
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": sk(files),
                "new_files": self._sorted_by_content(new_files),
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": sk(emails),
                "new_emails": self._sorted_by_content(new_emails),
                "new_trash": self._sorted_by_content(new_trash),
                "trash": sk(trash),
            },
        }
        return _json_safe(st)
