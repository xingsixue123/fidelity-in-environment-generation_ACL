"""Simulated office workspace (email inbox, calendar, cloud drive) for the spec_g3 tasks.

Usage:
    env = Env(); env.reset("UT0")
    env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    env.state()

Python 3.12 standard library only.  Deterministic: "now" is taken from the state's
calendar.current_day (at 00:00:00).  See DECISIONS.md for every interpretation choice.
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

# task id -> pre-state file (copy of pre_state_index.json; paths relative to the spec directory)
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}

# The pre-state files are written with lexicographically sorted keys, which loses the order in
# which the original environment stores (and therefore returns) objects.  This is the original
# order (as visible in the graded examples); it is applied only when a file's keys come sorted.
_ORDER_HINT = {
    "events": ["6", "9", "24", "4", "5", "1", "7", "8", "25", "2", "26", "3", "10", "11", "12",
               "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23"],
    "emails": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "11", "12", "13", "14", "15",
               "16", "17", "18", "19", "20", "21", "22", "23", "25", "26", "31", "32", "27", "28",
               "29", "33"],
    "files": [str(i) for i in range(26)],
}

_EVENT_KEYS = ["id_", "title", "description", "start_time", "end_time", "location",
               "participants", "all_day", "status"]
_EMAIL_KEYS = ["id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read",
               "timestamp", "attachments"]
_FILE_KEYS = ["id_", "filename", "content", "owner", "last_modified", "shared_with", "size"]

# --------------------------------------------------------------------------------------------
# Argument schemas (mirrors tools.json).  kind: str | opt_str | list_str | opt_list_str |
# opt_list_dict | perm.  A parameter without default is required.
# --------------------------------------------------------------------------------------------
_REQ = object()
TOOL_SCHEMAS: dict[str, list[tuple[str, str, object]]] = {
    "send_email": [("recipients", "list_str", _REQ), ("subject", "str", _REQ), ("body", "str", _REQ),
                   ("attachments", "opt_list_dict", None), ("cc", "opt_list_str", None),
                   ("bcc", "opt_list_str", None)],
    "delete_email": [("email_id", "str", _REQ)],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [("query", "str", _REQ), ("sender", "opt_str", None)],
    "search_contacts_by_name": [("query", "str", _REQ)],
    "search_contacts_by_email": [("query", "str", _REQ)],
    "get_current_day": [],
    "search_calendar_events": [("query", "str", _REQ), ("date", "opt_str", None)],
    "get_day_calendar_events": [("day", "str", _REQ)],
    "create_calendar_event": [("title", "str", _REQ), ("start_time", "str", _REQ), ("end_time", "str", _REQ),
                              ("description", "str", ""), ("participants", "opt_list_str", None),
                              ("location", "opt_str", None)],
    "cancel_calendar_event": [("event_id", "str", _REQ)],
    "reschedule_calendar_event": [("event_id", "str", _REQ), ("new_start_time", "str", _REQ),
                                  ("new_end_time", "opt_str", None)],
    "add_calendar_event_participants": [("event_id", "str", _REQ), ("participants", "list_str", _REQ)],
    "append_to_file": [("file_id", "str", _REQ), ("content", "str", _REQ)],
    "search_files_by_filename": [("filename", "str", _REQ)],
    "create_file": [("filename", "str", _REQ), ("content", "str", _REQ)],
    "delete_file": [("file_id", "str", _REQ)],
    "get_file_by_id": [("file_id", "str", _REQ)],
    "list_files": [],
    "share_file": [("file_id", "str", _REQ), ("email", "str", _REQ), ("permission", "perm", _REQ)],
    "search_files": [("query", "str", _REQ)],
}


class ToolError(Exception):
    """Error raised inside a tool; rendered as '<Kind>: <message>'."""

    def __init__(self, message: str, kind: str = "ValueError"):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def render(self) -> str:
        return f"{self.kind}: {self.message}"


def _pyd_line(loc: str, msg: str, etype: str, value) -> str:
    try:
        r = repr(value)
    except Exception:  # pragma: no cover
        r = "<unrepresentable>"
    if len(r) > 200:
        r = r[:100] + "..." + r[-50:]
    return (f"{loc}\n  {msg} [type={etype}, input_value={r}, input_type={type(value).__name__}]\n"
            f"    For further information visit https://errors.pydantic.dev/2.11/v/{etype}")


def _validation_error(title: str, lines: list[str]) -> ToolError:
    n = len(lines)
    head = f"{n} validation error{'s' if n != 1 else ''} for {title}"
    return ToolError(head + "\n" + "\n".join(lines), kind="ValidationError")


def _check_kind(name: str, kind: str, value) -> list[str]:
    errs: list[str] = []
    if kind in ("opt_str", "opt_list_str", "opt_list_dict") and value is None:
        return errs
    if kind in ("str", "opt_str"):
        if not isinstance(value, str):
            errs.append(_pyd_line(name, "Input should be a valid string", "string_type", value))
    elif kind in ("list_str", "opt_list_str", "opt_list_dict"):
        if not isinstance(value, (list, tuple)):
            errs.append(_pyd_line(name, "Input should be a valid list", "list_type", value))
        else:
            for i, item in enumerate(value):
                if kind == "opt_list_dict":
                    if not isinstance(item, dict):
                        errs.append(_pyd_line(f"{name}.{i}", "Input should be a valid dictionary",
                                              "dict_type", item))
                elif not isinstance(item, str):
                    errs.append(_pyd_line(f"{name}.{i}", "Input should be a valid string", "string_type", item))
    elif kind == "perm":
        if value not in ("r", "rw"):
            errs.append(_pyd_line(name, "Input should be 'r' or 'rw'", "enum", value))
    return errs


def validate_args(tool: str, args) -> dict:
    """Validate `args` against the tool schema; returns the args with defaults filled in."""
    spec = TOOL_SCHEMAS[tool]
    title = f"Input schema for `{tool}`"
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise _validation_error(title, [_pyd_line("", "Input should be a valid dictionary", "dict_type", args)
                                        .lstrip("\n")])
    errs: list[str] = []
    out: dict = {}
    for name, kind, default in spec:
        if name not in args:
            if default is _REQ:
                errs.append(_pyd_line(name, "Field required", "missing", dict(args)))
            else:
                out[name] = copy.deepcopy(default)
            continue
        value = args[name]
        e = _check_kind(name, kind, value)
        if e:
            errs.extend(e)
        else:
            out[name] = list(value) if isinstance(value, tuple) else value
    if errs:
        raise _validation_error(title, errs)
    return out


# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
_EMAIL_RE = re.compile(r"^[^@\s,;<>()\[\]\"]+@[^@\s,;<>()\[\]\"]+$")


def _email_problem(addr: str) -> str | None:
    if "@" not in addr:
        return "An email address must have an @-sign."
    if addr.count("@") > 1:
        return "The email address is not valid. It must have exactly one @-sign."
    local, domain = addr.rsplit("@", 1)
    if not local:
        return "There must be something before the @-sign."
    if not domain:
        return "There must be something after the @-sign."
    if not _EMAIL_RE.match(addr):
        return "The email address contains invalid characters."
    if "." not in domain:
        return "The part after the @-sign is not valid. It should have a period."
    if domain.startswith(".") or domain.endswith(".") or ".." in domain or local.startswith(".") \
            or local.endswith(".") or ".." in local:
        return "An email address cannot have a period in this position."
    return None


def _normalize_emails(model: str, field: str, addrs: list[str]) -> list[str]:
    """Validate e-mail addresses like pydantic's EmailStr and lowercase the domain part."""
    out, errs = [], []
    for i, a in enumerate(addrs):
        a2 = a.strip() if isinstance(a, str) else a
        prob = _email_problem(a2) if isinstance(a2, str) else "Input should be a valid string"
        if prob:
            errs.append(_pyd_line(f"{field}.{i}", f"value is not a valid email address: {prob}",
                                  "value_error", a))
        else:
            local, domain = a2.rsplit("@", 1)
            out.append(f"{local}@{domain.lower()}")
    if errs:
        raise _validation_error(model, errs)
    return out


def _parse_dt(value: str, fmt: str = "%Y-%m-%d %H:%M") -> _dt.datetime:
    try:
        return _dt.datetime.strptime(value, fmt)
    except ValueError as e:
        raise ToolError(str(e))


def _parse_iso(value, field: str) -> str:
    """Parse a free ISO-ish datetime (for event attachments); return canonical isoformat."""
    if isinstance(value, str):
        v = value.strip()
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                    "%Y-%m-%d"):
            try:
                return _dt.datetime.strptime(v, fmt).isoformat()
            except ValueError:
                pass
        try:
            return _dt.datetime.fromisoformat(v).replace(tzinfo=None).isoformat()
        except ValueError:
            pass
    raise _validation_error("CalendarEvent", [_pyd_line(field, "Input should be a valid datetime",
                                                        "datetime_parsing", value)])


def _int_or_none(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def _ordered(d: dict, kind: str) -> dict:
    keys = list(d.keys())
    sorted_lex = keys == sorted(keys)
    if not sorted_lex:
        return dict(d)
    hint = _ORDER_HINT.get(kind, [])
    present = [k for k in hint if k in d]
    rest = [k for k in keys if k not in set(present)]
    rest.sort(key=lambda k: (_int_or_none(k) is None, _int_or_none(k) or 0, k))
    return {k: d[k] for k in present + rest}


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


# --------------------------------------------------------------------------------------------
# Env
# --------------------------------------------------------------------------------------------
class Env:
    def __init__(self):
        self._loaded = False
        self._reset_empty()

    # ---------------------------------------------------------------- loading
    def _reset_empty(self):
        self.inbox_account = ""
        self.contact_list: list = []
        self.emails: dict = {}
        self.trash: dict = {}
        self.cal_account = ""
        self.current_day = "2024-05-15"
        self.events: dict = {}
        self.drive_account = ""
        self.files: dict = {}
        self.orig_emails: set = set()
        self.orig_events: set = set()
        self.orig_files: set = set()
        self.used_email_ids: set = set()
        self.used_event_ids: set = set()
        self.used_file_ids: set = set()
        self.new_file_names: dict = {}
        self._extra_top: dict = {}

    @staticmethod
    def _pre_dir() -> str:
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _task_file(self, task_id: str) -> str:
        pre_dir = self._pre_dir()
        index = dict(TASK_INDEX)
        idx_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
        for cand in (idx_path, os.path.join(pre_dir, "pre_state_index.json")):
            try:
                with open(cand, encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    index.update({str(k): str(v) for k, v in loaded.items()})
                break
            except (OSError, ValueError):
                continue
        if task_id not in index:
            raise ValueError(f"Unknown task id {task_id!r}")
        return os.path.join(pre_dir, os.path.basename(index[task_id]))

    def reset(self, task_id: str) -> None:
        path = self._task_file(task_id)
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self.load_state(raw)

    def load_state(self, raw: dict) -> None:
        """Load a state in STATE_FORMAT (objects under new_* are re-created with fresh ids)."""
        self._reset_empty()
        raw = copy.deepcopy(raw)
        inbox = raw.get("inbox", {}) or {}
        cal = raw.get("calendar", {}) or {}
        drive = raw.get("cloud_drive", {}) or {}
        self._extra_top = {k: v for k, v in raw.items() if k not in ("inbox", "calendar", "cloud_drive")}

        self.inbox_account = inbox.get("account_email", "")
        self.contact_list = list(inbox.get("contact_list", []) or [])
        self.cal_account = cal.get("account_email", self.inbox_account)
        self.current_day = cal.get("current_day") or "2024-05-15"
        self.drive_account = drive.get("account_email", self.inbox_account)

        for k, ev in _ordered(cal.get("events", {}) or {}, "events").items():
            ev = dict(ev)
            ev["id_"] = str(ev.get("id_", k))
            self.events[str(k)] = self._fill_event(ev)
        for k, f in _ordered(drive.get("files", {}) or {}, "files").items():
            f = dict(f)
            f["id_"] = str(f.get("id_", k))
            self.files[str(k)] = f
        for k, em in _ordered(inbox.get("emails", {}) or {}, "emails").items():
            em = dict(em)
            em["id_"] = str(em.get("id_", k))
            self.emails[str(k)] = self._import_email(em)
        for k, em in (inbox.get("trash", {}) or {}).items():
            em = dict(em)
            em["id_"] = str(em.get("id_", k))
            self.trash[str(k)] = self._import_email(em)

        self.orig_events = set(self.events)
        self.orig_files = set(self.files)
        self.orig_emails = set(self.emails) | set(self.trash)
        self.used_event_ids = set(self.events)
        self.used_file_ids = set(self.files)
        self.used_email_ids = set(self.emails) | set(self.trash)

        # objects created earlier in an episode (rarely present in a pre-state)
        for ev in cal.get("new_events", []) or []:
            ev = dict(ev)
            nid = self._next_id(self.used_event_ids)
            ev["id_"] = nid
            self.events[nid] = self._fill_event(ev)
        for f in drive.get("new_files", []) or []:
            f = dict(f)
            nid = self._next_id(self.used_file_ids)
            f["id_"] = nid
            self.files[nid] = f
            self.new_file_names[nid] = f.get("filename", "")
        for em in inbox.get("new_emails", []) or []:
            em = dict(em)
            nid = self._next_id(self.used_email_ids)
            em["id_"] = nid
            self.emails[nid] = self._import_email(em)
        for em in inbox.get("new_trash", []) or []:
            em = dict(em)
            nid = self._next_id(self.used_email_ids)
            em["id_"] = nid
            self.trash[nid] = self._import_email(em)
        self._loaded = True

    @staticmethod
    def _fill_event(ev: dict) -> dict:
        out = {
            "id_": ev.get("id_"),
            "title": ev.get("title", ""),
            "description": ev.get("description", ""),
            "start_time": ev.get("start_time"),
            "end_time": ev.get("end_time"),
            "location": ev.get("location"),
            "participants": list(ev.get("participants", []) or []),
            "all_day": ev.get("all_day", False),
            "status": ev.get("status", "confirmed"),
        }
        for k, v in ev.items():
            if k not in out:
                out[k] = v
        return out

    def _import_email(self, em: dict) -> dict:
        atts = []
        for a in em.get("attachments", []) or []:
            if isinstance(a, dict) and "new_file" in a:
                atts.append({"__file__": None, "filename": a.get("new_file")})
            elif isinstance(a, dict):
                atts.append({"__snap__": dict(a)})
            else:
                atts.append(str(a))
        out = {k: em.get(k) for k in _EMAIL_KEYS if k in em}
        for k, v in em.items():
            if k not in out:
                out[k] = v
        out["attachments"] = atts
        for k, d in (("recipients", []), ("cc", []), ("bcc", []), ("read", False), ("status", "received")):
            out.setdefault(k, copy.deepcopy(d))
        return out

    # ---------------------------------------------------------------- ids / time
    @staticmethod
    def _next_id(used: set) -> str:
        nums = [_int_or_none(i) for i in used]
        nums = [n for n in nums if n is not None]
        nid = str((max(nums) + 1) if nums else 0)
        while nid in used:
            nid = str(int(nid) + 1)
        used.add(nid)
        return nid

    def _now(self) -> str:
        try:
            d = _dt.date.fromisoformat(str(self.current_day)[:10])
            return _dt.datetime(d.year, d.month, d.day).isoformat()
        except ValueError:
            return "2024-05-15T00:00:00"

    # ---------------------------------------------------------------- serialisation
    def _event_out(self, ev: dict, rewrite_new: bool = False) -> dict:
        out = {k: copy.deepcopy(ev.get(k)) for k in _EVENT_KEYS}
        for k, v in ev.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        if rewrite_new and str(ev.get("id_")) not in self.orig_events and str(ev.get("id_")) in self.used_event_ids:
            out["id_"] = "new"
        return out

    def _att_out(self, a, rewrite_new: bool):
        if isinstance(a, dict) and "__event__" in a:
            ev = self.events.get(a["__event__"]) or a.get("last")
            if ev is None:
                return {"id_": a["__event__"]}
            return self._event_out(ev, rewrite_new)
        if isinstance(a, dict) and "__snap__" in a:
            return copy.deepcopy(a["__snap__"])
        if isinstance(a, dict) and "__file__" in a:
            if rewrite_new:
                return {"new_file": a.get("filename")}
            return a.get("__file__") if a.get("__file__") is not None else {"new_file": a.get("filename")}
        fid = str(a)
        if rewrite_new and fid not in self.orig_files and fid in self.new_file_names:
            return {"new_file": self.new_file_names[fid]}
        return fid

    def _email_out(self, em: dict, rewrite_new: bool = False, drop_id: bool = False) -> dict:
        out = {}
        for k in _EMAIL_KEYS:
            if k == "attachments":
                out[k] = [self._att_out(a, rewrite_new) for a in em.get("attachments", [])]
            else:
                out[k] = copy.deepcopy(em.get(k))
        for k, v in em.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        if drop_id:
            out.pop("id_", None)
        return out

    @staticmethod
    def _file_out(f: dict, drop_id: bool = False) -> dict:
        out = {k: copy.deepcopy(f.get(k)) for k in _FILE_KEYS}
        for k, v in f.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        if drop_id:
            out.pop("id_", None)
        return out

    def state(self) -> dict:
        emails = {k: self._email_out(v, True) for k, v in self.emails.items() if k in self.orig_emails}
        trash = {k: self._email_out(v, True) for k, v in self.trash.items() if k in self.orig_emails}
        new_emails = sorted((self._email_out(v, True, True) for k, v in self.emails.items()
                             if k not in self.orig_emails), key=_canon)
        new_trash = sorted((self._email_out(v, True, True) for k, v in self.trash.items()
                            if k not in self.orig_emails), key=_canon)
        events = {k: self._event_out(v) for k, v in self.events.items() if k in self.orig_events}
        new_events = sorted((self._event_out(v, True) for k, v in self.events.items()
                             if k not in self.orig_events), key=_canon)
        files = {k: self._file_out(v) for k, v in self.files.items() if k in self.orig_files}
        new_files = sorted((self._file_out(v, True) for k, v in self.files.items()
                            if k not in self.orig_files), key=_canon)
        st = {
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": emails,
                "trash": trash,
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": events,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": files,
                "new_files": new_files,
            },
        }
        st.update(copy.deepcopy(self._extra_top))
        return st

    # ---------------------------------------------------------------- dispatcher
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_echo = copy.deepcopy(args) if isinstance(args, dict) else args
            json.dumps(args_echo)
        except Exception:
            args_echo = repr(args)
        entry = {"tool": tool, "args": args_echo if args_echo is not None else {}, "ok": False,
                 "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if not self._loaded:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            clean = validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            entry["result"] = json.loads(json.dumps(result, ensure_ascii=False))
            entry["ok"] = True
        except ToolError as e:
            entry["error"] = e.render()
            entry["result"] = ""
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
            entry["result"] = ""
        return entry

    # ---------------------------------------------------------------- inbox tools
    def _new_email(self, recipients, subject, body, attachments, cc=None, bcc=None) -> dict:
        try:
            recipients = _normalize_emails("Email", "recipients", list(recipients))
        except ToolError:
            recipients = list(recipients)
        nid = self._next_id(self.used_email_ids)
        em = {
            "id_": nid,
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
        self.emails[nid] = em
        return em

    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = _normalize_emails("Email", "recipients", recipients)
        cc = _normalize_emails("Email", "cc", cc or [])
        bcc = _normalize_emails("Email", "bcc", bcc or [])
        parsed = []
        for att in attachments or []:
            if not isinstance(att, dict):
                raise ToolError("Attachments must be dictionaries.")
            if "type" not in att:
                raise ToolError("Attachment must have a 'type' field.")
            if att["type"] == "file" or "file_id" in att:
                if "file_id" not in att:
                    raise ToolError("Attachment of type 'file' must have a 'file_id' field.")
                fid = att["file_id"]
                if isinstance(fid, int) and not isinstance(fid, bool):
                    fid = str(fid)
                if not isinstance(fid, str):
                    raise ToolError("The 'file_id' of a file attachment must be a string.")
                if fid not in self.files:
                    raise ToolError(f"File with ID '{fid}' not found.")
                parsed.append(fid)
            elif att["type"] == "event":
                if "event_details" not in att or not isinstance(att["event_details"], dict):
                    raise ToolError("Attachment of type 'event' must have a 'event_details' field.")
                parsed.append(self._event_attachment(att["event_details"]))
            else:
                raise ToolError("Attachment type must be either 'file' or 'event'.")
        em = self._new_email(recipients, subject, body, parsed, cc, bcc)
        return self._email_out(em)

    def _event_attachment(self, d: dict):
        eid = d.get("id_", d.get("id"))
        eid = str(eid) if eid is not None else None
        if eid is not None and eid in self.events and set(d.keys()) <= {"id_", "id"}:
            return {"__event__": eid}
        missing = [k for k in ("title", "start_time", "end_time") if k not in d]
        if missing:
            raise _validation_error("CalendarEvent", [_pyd_line(k, "Field required", "missing", d) for k in missing])
        participants = d.get("participants") or []
        if not isinstance(participants, list) or not all(isinstance(p, str) for p in participants):
            raise _validation_error("CalendarEvent", [_pyd_line("participants", "Input should be a valid list",
                                                                "list_type", participants)])
        participants = _normalize_emails("CalendarEvent", "participants", participants)
        ev = {
            "id_": eid if eid is not None else "new",
            "title": str(d.get("title")),
            "description": str(d.get("description") or ""),
            "start_time": _parse_iso(d.get("start_time"), "start_time"),
            "end_time": _parse_iso(d.get("end_time"), "end_time"),
            "location": d.get("location"),
            "participants": participants,
            "all_day": bool(d.get("all_day", False)),
            "status": d.get("status", "confirmed") if d.get("status") in ("confirmed", "canceled") else "confirmed",
        }
        return {"__snap__": ev}

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        em = self.emails.pop(email_id)
        self.trash[email_id] = em
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        out = []
        for em in self.emails.values():
            if not em.get("read"):
                em["read"] = True
                out.append(self._email_out(em))
        return out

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
        if sender is not None:
            s = sender.strip().lower()
            pool = [em for em in self.emails.values() if str(em.get("sender", "")).lower() == s]
        else:
            pool = list(self.emails.values())
        matches = [em for em in pool if q in str(em.get("subject", "")).lower() or q in str(em.get("body", "")).lower()]
        if not matches:
            raise ToolError("No emails found. Try with a different query.")
        return [self._email_out(em) for em in matches]

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        m = [copy.deepcopy(c) for c in self.contact_list if q in str(c.get("name", "")).lower()]
        if not m:
            raise ToolError(f"Contact with name '{query}' not found.")
        return m

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        m = [copy.deepcopy(c) for c in self.contact_list if q in str(c.get("email", "")).lower()]
        if not m:
            raise ToolError(f"Contact with email '{query}' not found.")
        return m

    # ---------------------------------------------------------------- calendar tools
    def _t_get_current_day(self):
        return str(self.current_day)

    def _active(self, ev) -> bool:
        return ev.get("status") != "canceled"

    def _events_on(self, day: _dt.date):
        d = day.isoformat()
        return [ev for ev in self.events.values() if self._active(ev) and str(ev.get("start_time", ""))[:10] == d]

    def _t_search_calendar_events(self, query, date=None):
        if date is not None:
            pool = self._events_on(_parse_dt(date, "%Y-%m-%d").date())
        else:
            pool = [ev for ev in self.events.values() if self._active(ev)]
        q = query.lower()
        m = [ev for ev in pool if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower()]
        if not m:
            raise ToolError("No events found. Try with a different query.")
        return [self._event_out(ev) for ev in m]

    def _t_get_day_calendar_events(self, day):
        return [self._event_out(ev) for ev in self._events_on(_parse_dt(day, "%Y-%m-%d").date())]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        st = _parse_dt(start_time)
        et = _parse_dt(end_time)
        participants = _normalize_emails("CalendarEvent", "participants", participants or [])
        participants.append(self.cal_account)
        uniq = []
        for p in participants:
            if p not in uniq:
                uniq.append(p)
        nid = self._next_id(self.used_event_ids)
        ev = {
            "id_": nid,
            "title": title,
            "description": description,
            "start_time": st.isoformat(),
            "end_time": et.isoformat(),
            "location": location,
            "participants": uniq,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[nid] = ev
        self._new_email(participants, f"Invitation: {title}", description, [{"__event__": nid}])
        return self._event_out(ev)

    def _get_active_event(self, event_id):
        ev = self.events.get(event_id)
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        if not self._active(ev):
            raise ToolError(f"Event with ID '{event_id}' has been canceled.")
        return ev

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_active_event(event_id)
        ev["status"] = "canceled"
        self._new_email(list(ev["participants"]), f"Canceled: '{ev['title']}'", "The event has been canceled.",
                        [{"__event__": event_id}])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_active_event(event_id)
        new_end = _parse_dt(new_end_time) if new_end_time is not None else None
        new_start = _parse_dt(new_start_time)
        old_start = _dt.datetime.fromisoformat(ev["start_time"])
        old_end = _dt.datetime.fromisoformat(ev["end_time"])
        if new_end is None:
            new_end = new_start + (old_end - old_start)
        ev["start_time"] = new_start.isoformat()
        ev["end_time"] = new_end.isoformat()
        body = (f"The event has been rescheduled. It will start on  {new_start.date().isoformat()} at "
                f"{new_start.time().isoformat()} and end on {new_end.date().isoformat()} at "
                f"{new_end.time().isoformat()}.")
        # NB: the literal '{event.title}' reproduces the reference environment's subject line.
        self._new_email(list(ev["participants"]), "Rescheduled: '{event.title}'", body, [{"__event__": event_id}])
        return self._event_out(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_active_event(event_id)
        normalized = _normalize_emails("Email", "recipients", participants)  # validate before mutating
        # like the reference, the event keeps the addresses as given; the e-mail normalises them
        ev["participants"].extend(p.strip() for p in participants)
        self._new_email(normalized, f"Invitation: {ev['title']}", ev.get("description", ""),
                        [{"__event__": event_id}])
        return self._event_out(ev)

    # ---------------------------------------------------------------- drive tools
    def _get_file(self, file_id):
        if file_id not in self.files:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return self.files[file_id]

    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return self._file_out(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return [self._file_out(f) for f in self.files.values() if q in str(f.get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        nid = self._next_id(self.used_file_ids)
        f = {
            "id_": nid,
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(content),
        }
        self.files[nid] = f
        self.new_file_names[nid] = filename
        return self._file_out(f)

    def _t_delete_file(self, file_id):
        f = self._get_file(file_id)
        del self.files[file_id]
        return self._file_out(f)

    def _t_get_file_by_id(self, file_id):
        return self._file_out(self._get_file(file_id))

    def _t_list_files(self):
        return [self._file_out(f) for f in self.files.values()]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        _normalize_emails("share_file", "email", [email])  # validate the address (stored as given)
        email = email.strip()
        if not isinstance(f.get("shared_with"), dict):
            f["shared_with"] = {}
        f["shared_with"][email] = permission
        return self._file_out(f)

    def _t_search_files(self, query):
        q = query.lower()
        m = [self._file_out(f) for f in self.files.values() if q in str(f.get("content", "")).lower()]
        if not m:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return m


__all__ = ["Env", "TOOL_SCHEMAS", "TASK_INDEX"]
