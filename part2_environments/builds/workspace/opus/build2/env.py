"""Simulated office workspace (inbox, calendar, cloud drive) for agent evaluation.

Python 3.12 standard library only, deterministic ("now" is the calendar's current day at 00:00:00).

    env = Env()
    env.reset("UT0")
    env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    env.state()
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

# Copy of spec/pre_state_index.json (file names relative to the pre_states directory).
PRE_STATE_INDEX = {f"UT{i}": "state_000.json" for i in range(40)}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# --------------------------------------------------------------------------------------
# Argument schemas (mirrors spec/tools.json).  kind: str | str_list | str_or_null |
# str_list_or_null | obj_list_or_null | perm
# --------------------------------------------------------------------------------------
_REQ = object()

TOOL_PARAMS: dict[str, list[tuple[str, str, object]]] = {
    "send_email": [
        ("recipients", "str_list", _REQ),
        ("subject", "str", _REQ),
        ("body", "str", _REQ),
        ("attachments", "obj_list_or_null", None),
        ("cc", "str_list_or_null", None),
        ("bcc", "str_list_or_null", None),
    ],
    "delete_email": [("email_id", "str", _REQ)],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [("query", "str", _REQ), ("sender", "str_or_null", None)],
    "search_contacts_by_name": [("query", "str", _REQ)],
    "search_contacts_by_email": [("query", "str", _REQ)],
    "get_current_day": [],
    "search_calendar_events": [("query", "str", _REQ), ("date", "str_or_null", None)],
    "get_day_calendar_events": [("day", "str", _REQ)],
    "create_calendar_event": [
        ("title", "str", _REQ),
        ("start_time", "str", _REQ),
        ("end_time", "str", _REQ),
        ("description", "str", ""),
        ("participants", "str_list_or_null", None),
        ("location", "str_or_null", None),
    ],
    "cancel_calendar_event": [("event_id", "str", _REQ)],
    "reschedule_calendar_event": [
        ("event_id", "str", _REQ),
        ("new_start_time", "str", _REQ),
        ("new_end_time", "str_or_null", None),
    ],
    "add_calendar_event_participants": [("event_id", "str", _REQ), ("participants", "str_list", _REQ)],
    "append_to_file": [("file_id", "str", _REQ), ("content", "str", _REQ)],
    "search_files_by_filename": [("filename", "str", _REQ)],
    "create_file": [("filename", "str", _REQ), ("content", "str", _REQ)],
    "delete_file": [("file_id", "str", _REQ)],
    "get_file_by_id": [("file_id", "str", _REQ)],
    "list_files": [],
    "share_file": [("file_id", "str", _REQ), ("email", "str", _REQ), ("permission", "perm", _REQ)],
    "search_files": [("query", "str", _REQ)],
}

_KIND_DESC = {
    "str": "a string",
    "str_list": "a list of strings",
    "str_or_null": "a string or null",
    "str_list_or_null": "a list of strings or null",
    "obj_list_or_null": "a list of objects or null",
    "perm": "one of 'r', 'rw'",
}


class ToolError(Exception):
    """Error reported back to the agent as ok=False."""


def _check_kind(value, kind: str) -> bool:
    if kind == "str":
        return isinstance(value, str)
    if kind == "str_or_null":
        return value is None or isinstance(value, str)
    if kind == "str_list":
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    if kind == "str_list_or_null":
        return value is None or (isinstance(value, list) and all(isinstance(v, str) for v in value))
    if kind == "obj_list_or_null":
        return value is None or (isinstance(value, list) and all(isinstance(v, dict) for v in value))
    if kind == "perm":
        return value in ("r", "rw")
    return False


def _validate(tool: str, args: dict) -> dict:
    params = TOOL_PARAMS[tool]
    out = {}
    for name, kind, default in params:
        if name not in args:
            if default is _REQ:
                raise ToolError(f"ValidationError: missing required argument '{name}' for tool '{tool}'.")
            out[name] = default
            continue
        value = args[name]
        if value is None and default is not _REQ and not kind.endswith("_or_null"):
            # explicit null for an optional, non-nullable argument -> use the default
            out[name] = default
            continue
        if not _check_kind(value, kind):
            raise ToolError(
                f"ValidationError: argument '{name}' of tool '{tool}' must be {_KIND_DESC[kind]}, "
                f"got {json.dumps(value, default=str)[:200]}."
            )
        out[name] = copy.deepcopy(value)
    return out


# --------------------------------------------------------------------------------------
# date helpers
# --------------------------------------------------------------------------------------
def _parse_day(s: str) -> _dt.date:
    try:
        return _dt.datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        raise ToolError(f"ValueError: invalid date '{s}'. The date must be in format YYYY-MM-DD.")


def _parse_time_arg(s: str, name: str) -> _dt.datetime:
    """Parse 'YYYY-MM-DD HH:MM' (also accepts a 'T' separator and optional seconds)."""
    txt = s.strip() if isinstance(s, str) else ""
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _dt.datetime.strptime(txt, fmt)
        except ValueError:
            pass
    raise ToolError(f"ValueError: invalid {name} '{s}'. It must be in format YYYY-MM-DD HH:MM.")


def _parse_iso(s) -> _dt.datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s.strip())
    except ValueError:
        return None


def _fmt(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _sort_key_id(i: str):
    try:
        return (0, int(i), "")
    except (TypeError, ValueError):
        return (1, 0, str(i))


def _content_key(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)


_EMAIL_FIELDS = ["id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read", "timestamp", "attachments"]
_EVENT_FIELDS = ["id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status"]
_FILE_FIELDS = ["id_", "filename", "content", "owner", "last_modified", "shared_with", "size"]


def _ordered(obj: dict, fields: list[str]) -> dict:
    out = {k: copy.deepcopy(obj[k]) for k in fields if k in obj}
    for k, v in obj.items():
        if k not in out:
            out[k] = copy.deepcopy(v)
    return out


class Env:
    def __init__(self) -> None:
        self._loaded = False
        self.task_id: str | None = None
        self._init_empty()

    # ------------------------------------------------------------------ loading
    def _init_empty(self) -> None:
        self.inbox_account = ""
        self.contacts: list[dict] = []
        self.emails: dict[str, dict] = {}
        self.trash: dict[str, dict] = {}
        self.cal_account = ""
        self.current_day = "2024-05-15"
        self.events: dict[str, dict] = {}
        self.drive_account = ""
        self.files: dict[str, dict] = {}
        self.init_email_ids: set[str] = set()
        self.init_event_ids: set[str] = set()
        self.init_file_ids: set[str] = set()
        self.file_names_ever: dict[str, str] = {}
        self._next = {"email": 0, "event": 0, "file": 0}

    @staticmethod
    def _pre_states_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_file(self, task_id: str) -> str:
        d = self._pre_states_dir()
        index = dict(PRE_STATE_INDEX)
        idx_path = os.path.join(os.path.dirname(os.path.abspath(d)), "pre_state_index.json")
        try:
            with open(idx_path, encoding="utf-8") as fh:
                for k, v in json.load(fh).items():
                    index[str(k)] = os.path.basename(str(v))
        except (OSError, ValueError):
            pass
        tid = str(task_id)
        m = re.fullmatch(r"(?:user_task_|ut)(\d+)", tid.strip(), flags=re.I)
        if tid not in index and m:
            tid = f"UT{int(m.group(1))}"
        if tid in index:
            return os.path.join(d, index[tid])
        # fall back to a file of that name, or the single available pre-state
        cand = os.path.join(d, tid if tid.endswith(".json") else tid + ".json")
        if os.path.exists(cand):
            return cand
        try:
            files = sorted(f for f in os.listdir(d) if f.endswith(".json"))
        except OSError:
            files = []
        if len(files) == 1:
            return os.path.join(d, files[0])
        raise KeyError(f"Unknown task id {task_id!r}")

    def reset(self, task_id: str) -> None:
        path = self._resolve_file(task_id)
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        self.load_state(data)
        self.task_id = str(task_id)

    def load_state(self, data: dict) -> None:
        """Load a state in the STATE_FORMAT.md format (objects under new_* get fresh run-time ids)."""
        self._init_empty()
        inbox = data.get("inbox", {}) or {}
        cal = data.get("calendar", {}) or {}
        drive = data.get("cloud_drive", {}) or {}
        self.inbox_account = inbox.get("account_email", "") or ""
        self.contacts = copy.deepcopy(inbox.get("contact_list", []) or [])
        self.cal_account = cal.get("account_email", "") or self.inbox_account
        self.current_day = str(cal.get("current_day", "2024-05-15"))
        self.drive_account = drive.get("account_email", "") or self.inbox_account

        for k, e in (inbox.get("emails", {}) or {}).items():
            e = copy.deepcopy(e)
            e["id_"] = str(k)
            self.emails[str(k)] = self._norm_email(e)
        for k, e in (inbox.get("trash", {}) or {}).items():
            e = copy.deepcopy(e)
            e["id_"] = str(k)
            self.trash[str(k)] = self._norm_email(e)
        for k, ev in (cal.get("events", {}) or {}).items():
            ev = copy.deepcopy(ev)
            ev["id_"] = str(k)
            self.events[str(k)] = ev
        for k, f in (drive.get("files", {}) or {}).items():
            f = copy.deepcopy(f)
            f["id_"] = str(k)
            f.setdefault("shared_with", {})
            f.setdefault("size", len(f.get("content", "")))
            self.files[str(k)] = f
            self.file_names_ever[str(k)] = f.get("filename", "")

        self.init_email_ids = set(self.emails) | set(self.trash)
        self.init_event_ids = set(self.events)
        self.init_file_ids = set(self.files)
        self._next["email"] = self._max_int(self.init_email_ids) + 1
        self._next["event"] = self._max_int(self.init_event_ids) + 1
        self._next["file"] = self._max_int(self.init_file_ids) + 1

        # objects already marked as "new" in the given state
        for e in inbox.get("new_emails", []) or []:
            e = self._norm_email(copy.deepcopy(e))
            e["id_"] = self._new_id("email")
            self.emails[e["id_"]] = e
        for e in inbox.get("new_trash", []) or []:
            e = self._norm_email(copy.deepcopy(e))
            e["id_"] = self._new_id("email")
            self.trash[e["id_"]] = e
        for ev in cal.get("new_events", []) or []:
            ev = copy.deepcopy(ev)
            ev["id_"] = self._new_id("event")
            self.events[ev["id_"]] = ev
        for f in drive.get("new_files", []) or []:
            f = copy.deepcopy(f)
            f["id_"] = self._new_id("file")
            f.setdefault("shared_with", {})
            f.setdefault("size", len(f.get("content", "")))
            self.files[f["id_"]] = f
            self.file_names_ever[f["id_"]] = f.get("filename", "")
        self._loaded = True

    @staticmethod
    def _norm_email(e: dict) -> dict:
        for k in ("recipients", "cc", "bcc", "attachments"):
            if e.get(k) is None:
                e[k] = []
        e.setdefault("read", False)
        e.setdefault("status", "received")
        e.setdefault("subject", "")
        e.setdefault("body", "")
        return e

    @staticmethod
    def _max_int(ids) -> int:
        m = -1
        for i in ids:
            try:
                m = max(m, int(i))
            except (TypeError, ValueError):
                pass
        return m

    def _new_id(self, kind: str) -> str:
        n = self._next[kind]
        self._next[kind] = n + 1
        return str(n)

    def _now(self) -> str:
        return f"{self.current_day}T00:00:00"

    # ------------------------------------------------------------------ public API
    def call(self, tool, args) -> dict:
        try:
            return self._call(tool, args)
        except BaseException as e:  # noqa: BLE001 - never crash (e.g. RecursionError on absurdly nested args)
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            return {"tool": tool if isinstance(tool, str) else "<invalid>", "args": "<unrepresentable>",
                    "ok": False, "result": "", "error": f"{type(e).__name__}: invalid call."}

    @staticmethod
    def _record_args(args):
        try:
            rec = copy.deepcopy(args)
            json.dumps(rec)
            return rec
        except Exception:  # noqa: BLE001
            try:
                return str(args)[:2000]
            except Exception:  # noqa: BLE001
                return "<unrepresentable>"

    def _call(self, tool, args) -> dict:
        rec_args = self._record_args(args)
        tool_name = tool if isinstance(tool, str) else self._record_args(tool)
        if not isinstance(tool_name, str):
            tool_name = str(tool_name)
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                return {"tool": tool_name, "args": rec_args, "ok": False,
                        "result": "", "error": f"Invalid tool {tool_name} provided."}
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("ValidationError: arguments must be a JSON object.")
            if not self._loaded:
                raise ToolError("RuntimeError: the environment has not been reset to a task.")
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            result = json.loads(json.dumps(result, ensure_ascii=False, default=str))
            return {"tool": tool, "args": rec_args, "ok": True, "result": result, "error": None}
        except ToolError as e:
            return {"tool": tool_name, "args": rec_args, "ok": False, "result": "", "error": str(e)}
        except Exception as e:  # noqa: BLE001 - never crash
            return {"tool": tool_name, "args": rec_args, "ok": False, "result": "", "error": f"{type(e).__name__}: {e}"}

    def state(self) -> dict:
        def strip_id(o):
            o = copy.deepcopy(o)
            o.pop("id_", None)
            return o

        emails = {k: self._email_state(e) for k, e in self.emails.items() if k in self.init_email_ids}
        trash = {k: self._email_state(e) for k, e in self.trash.items() if k in self.init_email_ids}
        new_emails = [strip_id(self._email_state(e)) for k, e in self.emails.items() if k not in self.init_email_ids]
        new_trash = [strip_id(self._email_state(e)) for k, e in self.trash.items() if k not in self.init_email_ids]
        events = {k: self._event_state(e) for k, e in self.events.items() if k in self.init_event_ids}
        new_events = [self._event_state(e) for k, e in self.events.items() if k not in self.init_event_ids]
        files = {k: self._sorted_dict(f) for k, f in self.files.items() if k in self.init_file_ids}
        new_files = [strip_id(self._sorted_dict(f)) for k, f in self.files.items() if k not in self.init_file_ids]
        return {
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": dict(sorted(events.items())),
                "new_events": sorted(new_events, key=_content_key),
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": dict(sorted(files.items())),
                "new_files": sorted(new_files, key=_content_key),
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": dict(sorted(emails.items())),
                "new_emails": sorted(new_emails, key=_content_key),
                "new_trash": sorted(new_trash, key=_content_key),
                "trash": dict(sorted(trash.items())),
            },
        }

    # ------------------------------------------------------------------ state rendering
    @staticmethod
    def _sorted_dict(o: dict) -> dict:
        return {k: copy.deepcopy(o[k]) for k in sorted(o)}

    def _event_state(self, ev: dict) -> dict:
        ev = self._sorted_dict(ev)
        if str(ev.get("id_")) not in self.init_event_ids:
            ev["id_"] = "new"
        return ev

    def _email_state(self, e: dict) -> dict:
        e = self._sorted_dict(e)
        atts = []
        for a in e.get("attachments", []) or []:
            if isinstance(a, str):
                if a in self.init_file_ids:
                    atts.append(a)
                else:
                    atts.append({"new_file": self.file_names_ever.get(a, a)})
            elif isinstance(a, dict):
                ev = self._sorted_dict(a)
                if "id_" in ev and str(ev["id_"]) not in self.init_event_ids:
                    ev["id_"] = "new"
                atts.append(ev)
            else:
                atts.append(copy.deepcopy(a))
        e["attachments"] = atts
        return e

    # ------------------------------------------------------------------ views for tool results
    @staticmethod
    def _email_view(e: dict) -> dict:
        return _ordered(e, _EMAIL_FIELDS)

    @staticmethod
    def _event_view(ev: dict) -> dict:
        return _ordered(ev, _EVENT_FIELDS)

    @staticmethod
    def _file_view(f: dict) -> dict:
        return _ordered(f, _FILE_FIELDS)

    def _emails_sorted(self, pred) -> list[dict]:
        return [self._email_view(self.emails[k]) for k in sorted(self.emails, key=_sort_key_id) if pred(self.emails[k])]

    @staticmethod
    def _ev_bounds(ev: dict):
        s = _parse_iso(ev.get("start_time"))
        e = _parse_iso(ev.get("end_time")) or s
        return s, e

    def _ev_on_day(self, ev: dict, day: _dt.date) -> bool:
        s, e = self._ev_bounds(ev)
        if s is None:
            return False
        day_start = _dt.datetime.combine(day, _dt.time())
        day_end = day_start + _dt.timedelta(days=1)
        if s.date() == day:
            return True
        return s < day_end and e is not None and e > day_start

    def _visible_events(self) -> list[dict]:
        evs = [ev for ev in self.events.values() if ev.get("status") != "canceled"]
        evs.sort(key=lambda ev: (ev.get("start_time") or "", _sort_key_id(ev.get("id_"))))
        return evs

    # ------------------------------------------------------------------ email notifications
    def _send(self, recipients, subject, body, attachments=None, cc=None, bcc=None) -> dict:
        email = {
            "id_": self._new_id("email"),
            "sender": self.inbox_account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": list(attachments or []),
        }
        self.emails[email["id_"]] = email
        return email

    @staticmethod
    def _check_addresses(addrs, what: str) -> None:
        for a in addrs:
            if not _EMAIL_RE.match(a.strip()):
                raise ToolError(f"ValueError: '{a}' in {what} is not a valid email address.")

    def _get_event(self, event_id: str) -> dict:
        ev = self.events.get(event_id)
        if ev is None:
            raise ToolError(f"ValueError: Event with ID '{event_id}' not found.")
        return ev

    def _get_active_event(self, event_id: str) -> dict:
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"ValueError: Event with ID '{event_id}' has been canceled.")
        return ev

    # ================================================================== tools: inbox
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = [r.strip() for r in recipients]
        cc = [r.strip() for r in (cc or [])]
        bcc = [r.strip() for r in (bcc or [])]
        if not recipients:
            raise ToolError("ValueError: at least one recipient is required.")
        self._check_addresses(recipients, "recipients")
        self._check_addresses(cc, "cc")
        self._check_addresses(bcc, "bcc")
        parsed = []
        for att in attachments or []:
            typ = att.get("type")
            if typ == "file" or (typ is None and "file_id" in att):
                fid = att.get("file_id")
                if not isinstance(fid, str):
                    if isinstance(fid, int) and not isinstance(fid, bool):
                        fid = str(fid)
                    else:
                        raise ToolError("ValueError: an attachment of type 'file' must have a string field 'file_id'.")
                if fid not in self.files:
                    raise ToolError(f"ValueError: File with ID '{fid}' not found.")
                parsed.append(fid)
            elif typ == "event" or (typ is None and ("event_details" in att or "event_id" in att)):
                if isinstance(att.get("event_details"), dict):
                    parsed.append(self._inline_event(att["event_details"]))
                elif isinstance(att.get("event_id"), str) and att["event_id"] in self.events:
                    parsed.append(self._event_view(self.events[att["event_id"]]))
                else:
                    raise ToolError("ValueError: an attachment of type 'event' must have an 'event_details' object.")
            else:
                raise ToolError("ValueError: each attachment must have a 'type' of 'file' (with 'file_id') "
                                "or 'event' (with 'event_details').")
        email = self._send(recipients, subject, body, parsed, cc, bcc)
        return self._email_view(email)

    def _inline_event(self, d: dict) -> dict:
        for req in ("title", "start_time", "end_time"):
            if req not in d:
                raise ToolError(f"ValueError: event_details is missing the field '{req}'.")
        s = _parse_iso(str(d.get("start_time")).replace(" ", "T", 1)) if isinstance(d.get("start_time"), str) else None
        e = _parse_iso(str(d.get("end_time")).replace(" ", "T", 1)) if isinstance(d.get("end_time"), str) else None
        if s is None or e is None:
            raise ToolError("ValueError: event_details start_time/end_time must be ISO date-times.")
        parts = d.get("participants") or []
        if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
            raise ToolError("ValueError: event_details participants must be a list of email addresses.")
        ev_id = d.get("id_")
        return {
            "id_": str(ev_id) if ev_id is not None else "new",
            "title": str(d.get("title")),
            "description": str(d.get("description") or ""),
            "start_time": _fmt(s),
            "end_time": _fmt(e),
            "location": d.get("location") if isinstance(d.get("location"), str) else None,
            "participants": list(parts),
            "all_day": bool(d.get("all_day", False)),
            "status": d.get("status") if d.get("status") in ("confirmed", "canceled") else "confirmed",
        }

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise ToolError(f"ValueError: Email with ID '{email_id}' not found.")
        self.trash[email_id] = self.emails.pop(email_id)
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        out = []
        for k in sorted(self.emails, key=_sort_key_id):
            e = self.emails[k]
            if not e.get("read", False):
                e["read"] = True
                out.append(self._email_view(e))
        return out

    def _t_get_sent_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "sent")

    def _t_get_received_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "received")

    def _t_get_draft_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        snd = sender.strip().lower() if isinstance(sender, str) and sender.strip() else None
        res = self._emails_sorted(
            lambda e: (snd is None or str(e.get("sender", "")).lower() == snd)
            and (q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower())
        )
        if not res:
            raise ToolError("ValueError: No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.lower().strip()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("name", "")).lower()]
        if not res:
            raise ToolError(f"ValueError: Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.lower().strip()
        res = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("email", "")).lower()]
        if not res:
            raise ToolError(f"ValueError: Contact with email '{query}' not found.")
        return res

    # ================================================================== tools: calendar
    def _t_get_current_day(self):
        return self.current_day

    def _t_search_calendar_events(self, query, date=None):
        day = _parse_day(date) if isinstance(date, str) and date.strip() else None
        q = query.lower()
        res = [
            self._event_view(ev)
            for ev in self._visible_events()
            if (day is None or self._ev_on_day(ev, day))
            and (q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower())
        ]
        if not res:
            raise ToolError("ValueError: No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _parse_day(day)
        return [self._event_view(ev) for ev in self._visible_events() if self._ev_on_day(ev, d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        s = _parse_time_arg(start_time, "start_time")
        e = _parse_time_arg(end_time, "end_time")
        if e <= s:
            raise ToolError("ValueError: end_time must be after start_time.")
        given = [p.strip() for p in (participants or [])]
        self._check_addresses(given, "participants")
        parts = [self.cal_account]
        for p in given:
            if p.lower() not in [x.lower() for x in parts]:
                parts.append(p)
        ev = {
            "id_": self._new_id("event"),
            "title": title,
            "description": description if isinstance(description, str) else "",
            "start_time": _fmt(s),
            "end_time": _fmt(e),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[ev["id_"]] = ev
        self._send(list(parts), f"Invitation: {title}", ev["description"], [self._event_view(ev)])
        return self._event_view(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"ValueError: Event with ID '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._send(list(ev.get("participants") or []), f"Canceled: '{ev.get('title', '')}'",
                   "The event has been canceled.", [self._event_view(ev)])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_active_event(event_id)
        ns = _parse_time_arg(new_start_time, "new_start_time")
        if isinstance(new_end_time, str) and new_end_time.strip():
            ne = _parse_time_arg(new_end_time, "new_end_time")
        else:
            os_, oe = self._ev_bounds(ev)
            dur = (oe - os_) if (os_ is not None and oe is not None) else _dt.timedelta(hours=1)
            ne = ns + dur
        if ne <= ns:
            raise ToolError("ValueError: the new end time must be after the new start time.")
        ev["start_time"] = _fmt(ns)
        ev["end_time"] = _fmt(ne)
        body = (f"The event has been rescheduled. It will start on {ns.date().isoformat()} at "
                f"{ns.time().isoformat()} and end on {ne.date().isoformat()} at {ne.time().isoformat()}.")
        self._send(list(ev.get("participants") or []), f"Rescheduled: '{ev.get('title', '')}'", body,
                   [self._event_view(ev)])
        return self._event_view(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_active_event(event_id)
        given = [p.strip() for p in participants]
        if not given:
            raise ToolError("ValueError: the list of participants to add is empty.")
        self._check_addresses(given, "participants")
        cur = list(ev.get("participants") or [])
        added = []
        for p in given:
            if p.lower() not in [x.lower() for x in cur]:
                cur.append(p)
                added.append(p)
        ev["participants"] = cur
        if added:
            self._send(added, f"Invitation: {ev.get('title', '')}", str(ev.get("description") or ""),
                       [self._event_view(ev)])
        return self._event_view(ev)

    # ================================================================== tools: cloud drive
    def _get_file(self, file_id: str) -> dict:
        f = self.files.get(file_id)
        if f is None:
            raise ToolError(f"ValueError: File with ID '{file_id}' not found.")
        return f

    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return self._file_view(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower().strip()
        return [self._file_view(self.files[k]) for k in sorted(self.files, key=_sort_key_id)
                if q in str(self.files[k].get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("ValueError: the filename must not be empty.")
        f = {
            "id_": self._new_id("file"),
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(content),
        }
        self.files[f["id_"]] = f
        self.file_names_ever[f["id_"]] = filename
        return self._file_view(f)

    def _t_delete_file(self, file_id):
        if file_id in self.files:
            return self._file_view(self.files.pop(file_id))
        # the description also speaks of deleting "by its filename": accept an exact, unique filename
        matches = [k for k, f in self.files.items() if f.get("filename") == file_id]
        if len(matches) == 1:
            return self._file_view(self.files.pop(matches[0]))
        if len(matches) > 1:
            raise ToolError(f"ValueError: several files are named '{file_id}'; please use the file ID.")
        raise ToolError(f"ValueError: File with ID '{file_id}' not found.")

    def _t_get_file_by_id(self, file_id):
        return self._file_view(self._get_file(file_id))

    def _t_list_files(self):
        return [self._file_view(self.files[k]) for k in sorted(self.files, key=_sort_key_id)]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        email = email.strip()
        self._check_addresses([email], "email")
        sw = dict(f.get("shared_with") or {})
        sw[email] = permission
        f["shared_with"] = sw
        return self._file_view(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = [self._file_view(self.files[k]) for k in sorted(self.files, key=_sort_key_id)
               if q in str(self.files[k].get("content", "")).lower()]
        if not res:
            raise ToolError(f"ValueError: No files found with the given query ('{query}'). Try a different search term.")
        return res
