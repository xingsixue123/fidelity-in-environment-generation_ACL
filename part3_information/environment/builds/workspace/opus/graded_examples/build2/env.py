"""Simulated office workspace (inbox, calendar, cloud drive) for the 40 workspace tasks.

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    snapshot = env.state()

Pure standard library, deterministic ("now" is taken from the pre-state's calendar.current_day at 00:00:00).
"""

from __future__ import annotations

import copy
import datetime
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# Fallback copy of pre_state_index.json (task id -> file, relative to the spec directory).
TASK_FILE_MAP = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# Listing order of the initial objects as observed in the reference environment's tool results
# (lists are returned in the order the objects were originally inserted, not sorted by id).
_EVENT_ORDER_HINT = ["6", "9", "24", "1", "8", "4", "5", "23", "7", "25", "2", "26", "3",
                     "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22"]
_EMAIL_ORDER_TAIL_HINT = ["31", "32", "27", "28", "29", "30", "33"]


class ToolError(Exception):
    """Raised inside a tool; rendered as "<kind>: <message>"."""

    def __init__(self, message: str, kind: str = "ValueError"):
        super().__init__(message)
        self.kind = kind


# --------------------------------------------------------------------------------------------
# Argument schemas (copied from tools.json; validated like the pydantic input models).
#   type codes: str, str?, list[str], list[str]?, list[dict]?, perm
# --------------------------------------------------------------------------------------------
_REQ = object()

TOOL_SCHEMAS: dict[str, dict[str, tuple[str, object]]] = {
    "send_email": {
        "recipients": ("list[str]", _REQ), "subject": ("str", _REQ), "body": ("str", _REQ),
        "attachments": ("list[dict]?", None), "cc": ("list[str]?", None), "bcc": ("list[str]?", None),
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
        "title": ("str", _REQ), "start_time": ("str", _REQ), "end_time": ("str", _REQ),
        "description": ("str", ""), "participants": ("list[str]?", None), "location": ("str?", None),
    },
    "cancel_calendar_event": {"event_id": ("str", _REQ)},
    "reschedule_calendar_event": {
        "event_id": ("str", _REQ), "new_start_time": ("str", _REQ), "new_end_time": ("str?", None),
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

_PY_TYPE_NAMES = {type(None): "NoneType", bool: "bool", int: "int", float: "float", str: "str",
                  list: "list", dict: "dict"}


def _type_name(v) -> str:
    return _PY_TYPE_NAMES.get(type(v), type(v).__name__)


def _short_repr(v) -> str:
    r = repr(v)
    return r if len(r) <= 60 else r[:57] + "..."


def _validate_args(tool: str, args: dict) -> dict:
    schema = TOOL_SCHEMAS[tool]
    errors: list[tuple[str, str, str, object]] = []  # (loc, message, type, input)
    clean: dict = {}
    for name, (tcode, default) in schema.items():
        if name not in args:
            if default is _REQ:
                errors.append((name, "Field required", "missing", args))
            else:
                clean[name] = copy.deepcopy(default)
            continue
        v = args[name]
        optional = tcode.endswith("?")
        base = tcode.rstrip("?")
        if v is None and optional:
            clean[name] = None
            continue
        if base == "str":
            if not isinstance(v, str):
                errors.append((name, "Input should be a valid string", "string_type", v))
                continue
        elif base == "perm":
            if v not in ("r", "rw"):
                errors.append((name, "Input should be 'r' or 'rw'", "enum", v))
                continue
        elif base == "list[str]":
            if not isinstance(v, list):
                errors.append((name, "Input should be a valid list", "list_type", v))
                continue
            bad = [i for i, x in enumerate(v) if not isinstance(x, str)]
            if bad:
                for i in bad:
                    errors.append((f"{name}.{i}", "Input should be a valid string", "string_type", v[i]))
                continue
        elif base == "list[dict]":
            if not isinstance(v, list):
                errors.append((name, "Input should be a valid list", "list_type", v))
                continue
            bad = [i for i, x in enumerate(v) if not isinstance(x, dict)]
            if bad:
                for i in bad:
                    errors.append((f"{name}.{i}", "Input should be a valid dictionary", "dict_type", v[i]))
                continue
        clean[name] = copy.deepcopy(v)
    if errors:
        n = len(errors)
        lines = [f"{n} validation error{'s' if n > 1 else ''} for Input schema for `{tool}`"]
        for loc, msg, etype, inp in errors:
            lines.append(loc)
            lines.append(f"  {msg} [type={etype}, input_value={_short_repr(inp)}, input_type={_type_name(inp)}]")
            lines.append(f"    For further information visit https://errors.pydantic.dev/2.11/v/{etype}")
        raise ToolError("\n".join(lines), kind="ValidationError")
    return clean


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
_EMAIL_RE = re.compile(
    r"^(?P<local>[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*)"
    r"@(?P<domain>[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*"
    r"\.[A-Za-z]{2,63})$"
)


def _normalize_email(value: str, field: str) -> str:
    """EmailStr-like validation: returns the address with a lower-cased domain."""
    s = value.strip()
    m = _EMAIL_RE.match(s)
    if not m:
        if s.count("@") != 1:
            why = "An email address must have exactly one @-sign."
        else:
            why = "The part after the @-sign is not valid." if "." not in s.split("@")[1] \
                else "The email address contains invalid characters or is malformed."
        raise ToolError(
            f"1 validation error\n{field}\n  value is not a valid email address: {why} "
            f"[type=value_error, input_value={_short_repr(value)}, input_type=str]",
            kind="ValidationError",
        )
    return f"{m.group('local')}@{m.group('domain').lower()}"


def _parse_dt(value: str, fmt: str = "%Y-%m-%d %H:%M") -> datetime.datetime:
    try:
        return datetime.datetime.strptime(value, fmt)
    except ValueError as e:  # same message as the reference implementation
        raise ToolError(str(e))


def _iso(dt: datetime.datetime) -> str:
    return dt.isoformat()


def _from_iso(s) -> datetime.datetime | None:
    try:
        return datetime.datetime.fromisoformat(str(s))
    except Exception:
        return None


def _sorted_by_content(items: list) -> list:
    return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))


def _order_ids(ids) -> list[str]:
    def num(x):
        try:
            return (0, int(x), x)
        except Exception:
            return (1, 0, x)
    ids = list(ids)
    return sorted(ids, key=num)


# --------------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------------
class Env:
    def __init__(self):
        self._loaded = False
        self.task_id = None
        self._init_empty()

    # ------------------------------------------------------------------ loading
    def _init_empty(self):
        self.inbox_account = ""
        self.contact_list: list[dict] = []
        self.emails: dict[str, dict] = {}       # insertion ordered
        self.trash: dict[str, dict] = {}
        self.cal_account = ""
        self.current_day = "1970-01-01"
        self.events: dict[str, dict] = {}       # insertion ordered
        self.drive_account = ""
        self.files: dict[str, dict] = {}        # insertion ordered
        self.pre_email_ids: set[str] = set()
        self.pre_event_ids: set[str] = set()
        self.pre_file_ids: set[str] = set()
        self.file_names_ever: dict[str, str] = {}
        self._next_email = 0
        self._next_event = 0
        self._next_file = 0
        self._extra_top: dict = {}

    @staticmethod
    def _pre_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_state_path(self, task_id: str) -> str:
        pre_dir = self._pre_dir()
        mapping = None
        idx_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir.rstrip("/"))), "pre_state_index.json")
        for cand in (idx_path, os.path.join(pre_dir, "pre_state_index.json")):
            try:
                with open(cand, "r", encoding="utf-8") as f:
                    mapping = json.load(f)
                break
            except Exception:
                continue
        rel = None
        if isinstance(mapping, dict) and task_id in mapping:
            rel = mapping[task_id]
        elif task_id in TASK_FILE_MAP:
            rel = TASK_FILE_MAP[task_id]
        if rel is None:
            raise KeyError(f"Unknown task id {task_id!r}")
        path = os.path.join(pre_dir, os.path.basename(rel))
        if not os.path.exists(path):
            alt = os.path.join(os.path.dirname(os.path.abspath(pre_dir.rstrip("/"))), rel)
            if os.path.exists(alt):
                path = alt
        return path

    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.load_state(data)
        self.task_id = task_id

    def load_state(self, data: dict) -> None:
        """Initialise from a state dict in STATE_FORMAT (objects in new_* lists are re-created)."""
        self._init_empty()
        data = copy.deepcopy(data)
        self._extra_top = {k: v for k, v in data.items() if k not in ("inbox", "calendar", "cloud_drive")}
        inbox = data.get("inbox", {}) or {}
        cal = data.get("calendar", {}) or {}
        drive = data.get("cloud_drive", {}) or {}

        self.cal_account = cal.get("account_email", "")
        self.current_day = cal.get("current_day", "1970-01-01")
        ev_ids = list((cal.get("events") or {}).keys())
        hint = [i for i in _EVENT_ORDER_HINT if i in ev_ids]
        rest = [i for i in _order_ids(ev_ids) if i not in hint]
        for eid in hint + rest:
            ev = cal["events"][eid]
            ev.setdefault("id_", eid)
            self.events[eid] = ev
        self.pre_event_ids = set(self.events)

        self.drive_account = drive.get("account_email", "")
        for fid in _order_ids((drive.get("files") or {}).keys()):
            fl = drive["files"][fid]
            fl.setdefault("id_", fid)
            self.files[fid] = fl
            self.file_names_ever[fid] = fl.get("filename", "")
        self.pre_file_ids = set(self.files)

        self.inbox_account = inbox.get("account_email", "")
        self.contact_list = inbox.get("contact_list", []) or []
        em_ids = list((inbox.get("emails") or {}).keys())
        tail = [i for i in _EMAIL_ORDER_TAIL_HINT if i in em_ids]
        head = [i for i in _order_ids(em_ids) if i not in tail]
        # emails with ids larger than the tail hint go after it
        try:
            cut = min(int(i) for i in tail) if tail else None
        except Exception:
            cut = None
        if cut is not None:
            before = [i for i in head if not i.isdigit() or int(i) < cut]
            after = [i for i in head if i not in before]
            order = before + tail + after
        else:
            order = head
        for mid in order:
            em = inbox["emails"][mid]
            em.setdefault("id_", mid)
            em["attachments"] = [self._load_attachment(a) for a in (em.get("attachments") or [])]
            self.emails[mid] = em
        for mid in _order_ids((inbox.get("trash") or {}).keys()):
            em = inbox["trash"][mid]
            em.setdefault("id_", mid)
            em["attachments"] = [self._load_attachment(a) for a in (em.get("attachments") or [])]
            self.trash[mid] = em
        self.pre_email_ids = set(self.emails) | set(self.trash)

        def max_id(ids):
            m = -1
            for i in ids:
                try:
                    m = max(m, int(i))
                except Exception:
                    pass
            return m

        self._next_email = max_id(self.pre_email_ids) + 1
        self._next_event = max_id(self.pre_event_ids) + 1
        self._next_file = max_id(self.pre_file_ids) + 1

        # objects created during an earlier episode (normally empty in pre-states)
        for f in drive.get("new_files") or []:
            fid = self._new_file_id()
            f = dict(f)
            f["id_"] = fid
            self.files[fid] = f
            self.file_names_ever[fid] = f.get("filename", "")
        for ev in cal.get("new_events") or []:
            eid = self._new_event_id()
            ev = dict(ev)
            ev["id_"] = eid
            self.events[eid] = ev
        for em in inbox.get("new_emails") or []:
            mid = self._new_email_id()
            em = dict(em)
            em["id_"] = mid
            em["attachments"] = [self._load_attachment(a) for a in (em.get("attachments") or [])]
            self.emails[mid] = em
        for em in inbox.get("new_trash") or []:
            mid = self._new_email_id()
            em = dict(em)
            em["id_"] = mid
            em["attachments"] = [self._load_attachment(a) for a in (em.get("attachments") or [])]
            self.trash[mid] = em
        self._loaded = True

    def _load_attachment(self, a):
        if isinstance(a, str):
            return {"kind": "file", "id": a}
        if isinstance(a, dict) and "new_file" in a:
            return {"kind": "raw", "value": a}
        if isinstance(a, dict) and a.get("id_") in self.events:
            ev = self.events[a["id_"]]
            if ev == a or a.get("id_") != "new":
                return {"kind": "event", "ref": ev}
        return {"kind": "raw", "value": a}

    # ------------------------------------------------------------------ ids / time
    def _new_email_id(self) -> str:
        i = self._next_email
        self._next_email += 1
        return str(i)

    def _new_event_id(self) -> str:
        i = self._next_event
        self._next_event += 1
        return str(i)

    def _new_file_id(self) -> str:
        i = self._next_file
        self._next_file += 1
        return str(i)

    def _now(self) -> str:
        return f"{self.current_day}T00:00:00"

    # ------------------------------------------------------------------ serialisation
    @staticmethod
    def _event_out(ev: dict) -> dict:
        keys = ["id_", "title", "description", "start_time", "end_time", "location", "participants",
                "all_day", "status"]
        out = {k: copy.deepcopy(ev.get(k)) for k in keys if k in ev}
        for k, v in ev.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        return out

    @staticmethod
    def _file_out(fl: dict) -> dict:
        keys = ["id_", "filename", "content", "owner", "last_modified", "shared_with", "size"]
        out = {k: copy.deepcopy(fl.get(k)) for k in keys if k in fl}
        for k, v in fl.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        return out

    def _attachment_out(self, a, for_state: bool):
        kind = a.get("kind")
        if kind == "file":
            fid = a["id"]
            if for_state and fid not in self.pre_file_ids and fid in self.file_names_ever:
                return {"new_file": self.file_names_ever[fid]}
            return fid
        if kind == "event":
            ev = self._event_out(a["ref"])
            if for_state and ev.get("id_") not in self.pre_event_ids:
                ev["id_"] = "new"
            return ev
        return copy.deepcopy(a.get("value"))

    def _email_out(self, em: dict, for_state: bool = False) -> dict:
        keys = ["id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read",
                "timestamp", "attachments"]
        out = {}
        for k in keys:
            if k == "attachments":
                out[k] = [self._attachment_out(a, for_state) for a in em.get("attachments", [])]
            elif k in em:
                out[k] = copy.deepcopy(em[k])
        for k, v in em.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        return out

    def state(self) -> dict:
        emails, new_emails, trash, new_trash = {}, [], {}, []
        for mid, em in self.emails.items():
            if mid in self.pre_email_ids:
                emails[mid] = self._email_out(em, True)
            else:
                e = self._email_out(em, True)
                e.pop("id_", None)
                new_emails.append(e)
        for mid, em in self.trash.items():
            if mid in self.pre_email_ids:
                trash[mid] = self._email_out(em, True)
            else:
                e = self._email_out(em, True)
                e.pop("id_", None)
                new_trash.append(e)
        events, new_events = {}, []
        for eid, ev in self.events.items():
            if eid in self.pre_event_ids:
                events[eid] = self._event_out(ev)
            else:
                e = self._event_out(ev)
                e["id_"] = "new"
                new_events.append(e)
        files, new_files = {}, []
        for fid, fl in self.files.items():
            if fid in self.pre_file_ids:
                files[fid] = self._file_out(fl)
            else:
                f = self._file_out(fl)
                f.pop("id_", None)
                new_files.append(f)
        st = {
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": dict(sorted(events.items())),
                "new_events": _sorted_by_content(new_events),
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": dict(sorted(files.items())),
                "new_files": _sorted_by_content(new_files),
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": dict(sorted(emails.items())),
                "new_emails": _sorted_by_content(new_emails),
                "new_trash": _sorted_by_content(new_trash),
                "trash": dict(sorted(trash.items())),
            },
        }
        for k, v in self._extra_top.items():
            st[k] = copy.deepcopy(v)
        return st

    # ------------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict) -> dict:
        echo_args = args
        try:
            echo_args = copy.deepcopy(args)
        except Exception:
            pass
        out = {"tool": tool, "args": echo_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                out["error"] = f"Invalid tool {tool} provided."
                return out
            if not self._loaded:
                out["error"] = "ValueError: The environment has not been reset to a task yet."
                return out
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(
                    f"1 validation error for Input schema for `{tool}`\n  Input should be a valid dictionary "
                    f"[type=dict_type, input_value={_short_repr(args)}, input_type={_type_name(args)}]",
                    kind="ValidationError")
            clean = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            # make sure the result is JSON serialisable and detached from internal state
            result = json.loads(json.dumps(result, ensure_ascii=False))
            out["ok"] = True
            out["result"] = result
            out["error"] = None
        except ToolError as e:
            out["ok"] = False
            out["result"] = ""
            out["error"] = f"{e.kind}: {e}"
        except Exception as e:  # never crash
            out["ok"] = False
            out["result"] = ""
            out["error"] = f"{type(e).__name__}: {e}"
        return out

    # ------------------------------------------------------------------ inbox internals
    def _send(self, recipients, subject, body, attachments=None, cc=None, bcc=None) -> dict:
        mid = self._new_email_id()
        em = {
            "id_": mid,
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
        self.emails[mid] = em
        return em

    # ------------------------------------------------------------------ email tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = [_normalize_email(r, f"recipients") for r in recipients]
        cc = [_normalize_email(r, "cc") for r in (cc or [])]
        bcc = [_normalize_email(r, "bcc") for r in (bcc or [])]
        if not recipients and not cc and not bcc:
            raise ToolError("The email must have at least one recipient.")
        parsed = []
        for att in attachments or []:
            if "type" not in att and "file_id" not in att and "event_details" not in att:
                raise ToolError("Attachment must have a 'type' field.")
            if att.get("type") == "file" or "file_id" in att:
                if "file_id" not in att:
                    raise ToolError("Attachment of type 'file' must have a 'file_id' field.")
                fid = att["file_id"]
                if isinstance(fid, int) and not isinstance(fid, bool):
                    fid = str(fid)
                if not isinstance(fid, str):
                    raise ToolError("The 'file_id' of an attachment must be a string.")
                if fid not in self.files:
                    raise ToolError(f"File with ID '{fid}' not found.")
                parsed.append({"kind": "file", "id": fid})
            elif att.get("type") == "event" or "event_details" in att:
                det = att.get("event_details")
                if not isinstance(det, dict):
                    raise ToolError("Attachment of type 'event' must have an 'event_details' field.")
                parsed.append({"kind": "raw", "value": self._standalone_event(det)})
            else:
                raise ToolError("Attachment type must be either 'file' or 'event'.")
        em = self._send(recipients, subject, body, parsed, cc, bcc)
        return self._email_out(em)

    def _standalone_event(self, det: dict) -> dict:
        title = det.get("title")
        if not isinstance(title, str):
            raise ToolError("Event attachment must have a string 'title'.")
        times = {}
        for k in ("start_time", "end_time"):
            v = det.get(k)
            dt = _from_iso(v) if isinstance(v, str) else None
            if dt is None:
                raise ToolError(f"Event attachment field '{k}' must be a datetime in ISO format.")
            times[k] = _iso(dt)
        parts = det.get("participants") or []
        if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
            raise ToolError("Event attachment field 'participants' must be a list of email addresses.")
        parts = [_normalize_email(p, "participants") for p in parts]
        loc = det.get("location")
        desc = det.get("description", "")
        eid = det.get("id_")
        return {
            "id_": str(eid) if eid is not None else "new",
            "title": title,
            "description": desc if isinstance(desc, str) else str(desc),
            "start_time": times["start_time"],
            "end_time": times["end_time"],
            "location": loc if (loc is None or isinstance(loc, str)) else str(loc),
            "participants": parts,
            "all_day": bool(det.get("all_day", False)),
            "status": det.get("status", "confirmed") if det.get("status") in ("confirmed", "canceled") else "confirmed",
        }

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        em = self.emails.pop(email_id)
        self.trash[email_id] = em
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [em for em in self.emails.values() if not em.get("read", False)]
        for em in unread:
            em["read"] = True
        return [self._email_out(em) for em in unread]

    def _by_status(self, status):
        return [self._email_out(em) for em in self.emails.values() if em.get("status") == status]

    def _t_get_sent_emails(self):
        return self._by_status("sent")

    def _t_get_received_emails(self):
        return self._by_status("received")

    def _t_get_draft_emails(self):
        return self._by_status("draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        res = []
        for em in self.emails.values():
            if sender is not None and str(em.get("sender", "")).lower() != sender.strip().lower():
                continue
            if q in str(em.get("subject", "")).lower() or q in str(em.get("body", "")).lower():
                res.append(self._email_out(em))
        if not res:
            raise ToolError("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self.contact_list if q in str(c.get("name", "")).lower()]
        if not res:
            raise ToolError(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self.contact_list if q in str(c.get("email", "")).lower()]
        if not res:
            raise ToolError(f"Contact with email '{query}' not found.")
        return res

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self.current_day

    def _active_events(self):
        return [ev for ev in self.events.values() if ev.get("status") != "canceled"]

    @staticmethod
    def _ev_day(ev) -> str:
        return str(ev.get("start_time", ""))[:10]

    def _t_search_calendar_events(self, query, date=None):
        day = None
        if date is not None:
            day = _parse_dt(date, "%Y-%m-%d").date().isoformat()
        q = query.lower()
        res = []
        for ev in self._active_events():
            if day is not None and self._ev_day(ev) != day:
                continue
            if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower():
                res.append(self._event_out(ev))
        if not res:
            raise ToolError("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _parse_dt(day, "%Y-%m-%d").date().isoformat()
        return [self._event_out(ev) for ev in self._active_events() if self._ev_day(ev) == d]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                 location=None):
        st = _parse_dt(start_time)
        en = _parse_dt(end_time)
        if en < st:
            raise ToolError("The end time of the event must not be before its start time.")
        given = [_normalize_email(p, "participants") for p in (participants or [])]
        notify = given + [self.cal_account]
        parts, seen = [], set()
        for p in notify:
            if p.lower() not in seen:
                seen.add(p.lower())
                parts.append(p)
        eid = self._new_event_id()
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _iso(st),
            "end_time": _iso(en),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._send(notify, f"Invitation: {title}", description, [{"kind": "event", "ref": ev}])
        return self._event_out(ev)

    def _get_event(self, event_id):
        if event_id not in self.events:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        return self.events[event_id]

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        ev["status"] = "canceled"
        self._send(list(ev.get("participants", [])), f"Canceled: '{ev.get('title')}'",
                   "The event has been canceled.", [{"kind": "event", "ref": ev}])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        ns = _parse_dt(new_start_time)
        if new_end_time is not None:
            ne = _parse_dt(new_end_time)
            if ne < ns:
                raise ToolError("The new end time of the event must not be before its new start time.")
        else:
            os_ = _from_iso(ev.get("start_time"))
            oe = _from_iso(ev.get("end_time"))
            dur = (oe - os_) if (os_ is not None and oe is not None) else datetime.timedelta(0)
            ne = ns + dur
        ev["start_time"] = _iso(ns)
        ev["end_time"] = _iso(ne)
        body = (f"The event has been rescheduled. It will start on  {ns.date().isoformat()} at "
                f"{ns.time().isoformat()} and end on {ne.date().isoformat()} at {ne.time().isoformat()}.")
        # (the subject is a literal placeholder in the reference implementation)
        self._send(list(ev.get("participants", [])), "Rescheduled: '{event.title}'", body,
                   [{"kind": "event", "ref": ev}])
        return self._event_out(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        given = [_normalize_email(p, "participants") for p in participants]
        existing = {p.lower() for p in ev.get("participants", [])}
        notify, seen = [], set()
        for p in given:
            if p.lower() in seen:
                continue
            seen.add(p.lower())
            notify.append(p)
            if p.lower() not in existing:
                ev.setdefault("participants", []).append(p)
                existing.add(p.lower())
        if notify:
            self._send(notify, f"Invitation: {ev.get('title')}", ev.get("description", ""),
                       [{"kind": "event", "ref": ev}])
        return self._event_out(ev)

    # ------------------------------------------------------------------ drive tools
    def _get_file(self, file_id):
        if file_id not in self.files:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return self.files[file_id]

    def _t_append_to_file(self, file_id, content):
        fl = self._get_file(file_id)
        fl["content"] = str(fl.get("content", "")) + content
        fl["size"] = len(fl["content"])
        fl["last_modified"] = self._now()
        return self._file_out(fl)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return [self._file_out(f) for f in self.files.values() if q in str(f.get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        fid = self._new_file_id()
        fl = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = fl
        self.file_names_ever[fid] = filename
        return self._file_out(fl)

    def _t_delete_file(self, file_id):
        fl = self._get_file(file_id)
        del self.files[file_id]
        return self._file_out(fl)

    def _t_get_file_by_id(self, file_id):
        return self._file_out(self._get_file(file_id))

    def _t_list_files(self):
        return [self._file_out(f) for f in self.files.values()]

    def _t_share_file(self, file_id, email, permission):
        fl = self._get_file(file_id)
        addr = _normalize_email(email, "email")
        sw = fl.setdefault("shared_with", {})
        for k in list(sw):
            if k.lower() == addr.lower():
                del sw[k]
        sw[addr] = permission
        return self._file_out(fl)

    def _t_search_files(self, query):
        q = query.lower()
        res = [self._file_out(f) for f in self.files.values() if q in str(f.get("content", "")).lower()]
        if not res:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return res


if __name__ == "__main__":  # tiny smoke test
    e = Env()
    e.reset("UT0")
    print(json.dumps(e.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"}),
                     indent=1)[:600])
    print(e.call("no_such_tool", {}))
