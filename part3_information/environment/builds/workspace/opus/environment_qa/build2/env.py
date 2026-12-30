"""Simulated office workspace (email inbox, calendar, cloud drive) exposing the 24 tools of the spec.

    env = Env()
    env.reset("UT0")
    env.call("get_current_day", {})   # -> {"tool", "args", "ok", "result", "error"}
    env.state()                        # canonical JSON snapshot (STATE_FORMAT.md)

Python 3.12 standard library only, deterministic, no I/O except reading the pre-states.
"""

from __future__ import annotations

import ast
import copy
import datetime as _dt
import json
import os
import re
import unicodedata

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json; paths are relative to the spec directory)
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}


# ----------------------------------------------------------------------------------------------------------------
# CPython 3.12 `list(set(strings))` order with PYTHONHASHSEED=0 (SipHash-1-3 with a zero key + setobject.c probing)
# ----------------------------------------------------------------------------------------------------------------

_M64 = (1 << 64) - 1


def _rotl(x, b):
    return ((x << b) | (x >> (64 - b))) & _M64


def _sip_round(v0, v1, v2, v3):
    v0 = (v0 + v1) & _M64
    v2 = (v2 + v3) & _M64
    v1 = _rotl(v1, 13) ^ v0
    v3 = _rotl(v3, 16) ^ v2
    v0 = _rotl(v0, 32)
    v2 = (v2 + v1) & _M64
    v0 = (v0 + v3) & _M64
    v1 = _rotl(v1, 17) ^ v2
    v3 = _rotl(v3, 21) ^ v0
    v2 = _rotl(v2, 32)
    return v0, v1, v2, v3


def _siphash13(data: bytes, k0: int = 0, k1: int = 0) -> int:
    v0 = k0 ^ 0x736F6D6570736575
    v1 = k1 ^ 0x646F72616E646F6D
    v2 = k0 ^ 0x6C7967656E657261
    v3 = k1 ^ 0x7465646279746573
    n = len(data)
    b = (n << 56) & _M64
    full = n - (n % 8)
    for off in range(0, full, 8):
        mi = int.from_bytes(data[off:off + 8], "little")
        v3 ^= mi
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
        v0 ^= mi
    tail = data[full:]
    b |= int.from_bytes(tail, "little") if tail else 0
    v3 ^= b
    v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    v0 ^= b
    v2 ^= 0xFF
    for _ in range(3):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    return (v0 ^ v1) ^ (v2 ^ v3)


def _str_hash_seed0(s: str) -> int:
    if not s:
        return 0
    mx = max(map(ord, s))
    if mx < 0x100:
        data = s.encode("latin-1")
    elif mx < 0x10000:
        data = s.encode("utf-16-le", "surrogatepass")
    else:
        data = s.encode("utf-32-le", "surrogatepass")
    x = _siphash13(data)
    if x >= 1 << 63:
        x -= 1 << 64
    return -2 if x == -1 else x


def _insert_clean(table, mask, key, h):
    perturb = h & _M64
    i = h & mask
    while True:
        if table[i] is None:
            table[i] = (h, key)
            return
        if i + 9 <= mask:
            for j in range(1, 10):
                if table[i + j] is None:
                    table[i + j] = (h, key)
                    return
        perturb >>= 5
        i = (i * 5 + 1 + perturb) & mask


def set_order(items):
    """list(set(items)) as produced by CPython 3.12 run with PYTHONHASHSEED=0 (items: strings)."""
    mask, table, fill, used = 7, [None] * 8, 0, 0
    for key in items:
        h = _str_hash_seed0(key)
        perturb = h & _M64
        i = h & mask
        found = placed = False
        while True:
            probes = 9 if i + 9 <= mask else 0
            j = i
            while True:
                entry = table[j]
                if entry is None:
                    table[j] = (h, key)
                    placed = True
                    break
                if entry[0] == h and entry[1] == key:
                    found = True
                    break
                if probes == 0:
                    break
                probes -= 1
                j += 1
            if placed or found:
                break
            perturb >>= 5
            i = (i * 5 + 1 + perturb) & mask
        if found:
            continue
        fill += 1
        used += 1
        if fill * 5 >= mask * 3:
            minused = used * 2 if used > 50000 else used * 4
            newsize = 8
            while newsize <= minused:
                newsize <<= 1
            old, mask, table = table, newsize - 1, [None] * newsize
            for e in old:
                if e is not None:
                    _insert_clean(table, mask, e[1], e[0])
            fill = used
    return [e[1] for e in table if e is not None]


# ----------------------------------------------------------------------------------------------------------------
# errors and helpers
# ----------------------------------------------------------------------------------------------------------------


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def text(self) -> str:
        return f"{self.kind}: {self.message}"


def _verr(msg):
    return ToolError("ValidationError", msg)


def _value_error(msg):
    return ToolError("ValueError", msg)


def _idkey(k):
    k = str(k)
    return (0, int(k), "") if re.fullmatch(r"[0-9]+", k) else (1, 0, k)


def _next_id(keys, default=-1):
    nums = [int(k) for k in keys if re.fullmatch(r"[0-9]+", str(k))]
    return str(max(nums, default=default) + 1)


def _fmt_dt(d: _dt.datetime) -> str:
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}T{d.hour:02d}:{d.minute:02d}:{d.second:02d}"


def _parse_stored_dt(s) -> _dt.datetime:
    d = _dt.datetime.fromisoformat(str(s))
    return d.replace(tzinfo=None, microsecond=0)


def _strptime(value: str, fmt: str) -> _dt.datetime:
    try:
        return _dt.datetime.strptime(value, fmt)
    except Exception:
        raise _value_error(f"time data {value!r} does not match format {fmt!r}")


def _sort_by_content(records):
    return sorted(records, key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False))


# --- e-mail address validation / normalisation (pydantic EmailStr + email_validator, simplified) -------------------

_NAME_CHARS = r"[\w!#$%&'*+\-/=?^_`{|}~]"
_PRETTY_EMAIL_RE = re.compile(
    rf'\s*(?:((?:{_NAME_CHARS}+\s+)*{_NAME_CHARS}+)|"((?:[^"]|\")+)")?\s*<(.+)>\s*', re.S
)
_ATEXT = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'*+-/=?^_`{|}~")
_SPECIAL_USE = {"arpa", "invalid", "local", "localhost", "onion", "test"}


def _email_reason(value: str):
    """Return (normalised_address, None) or (None, reason)."""
    if len(value) > 2048:
        return None, "Length must not exceed 2048 characters"
    m = _PRETTY_EMAIL_RE.fullmatch(value)
    if m:
        value = m.group(3)
    email = value.strip()
    if "@" not in email:
        return None, "An email address must have an @-sign."
    local, domain = email.rsplit("@", 1)
    if not local:
        return None, "There must be something before the @-sign."
    if not domain:
        return None, "There must be something after the @-sign."
    for ch in local:
        if ch in _ATEXT or ch == ".":
            continue
        if ord(ch) > 127 and unicodedata.category(ch)[0] in "LMNPS":
            continue
        return None, f"The email address contains invalid characters before the @-sign: {ch!r}."
    if local.startswith("."):
        return None, "An email address cannot start with a period."
    if local.endswith("."):
        return None, "An email address cannot have a period immediately before the @-sign."
    if ".." in local:
        return None, "An email address cannot have two periods in a row."
    local = unicodedata.normalize("NFC", local)
    if len(local) > 64:
        return None, "The email address is too long before the @-sign."
    domain = unicodedata.normalize("NFC", domain).lower()
    if domain.endswith("."):
        return None, "An email address cannot end with a period."
    if domain.startswith("."):
        return None, "An email address cannot have a period immediately after the @-sign."
    labels = domain.split(".")
    if any(lab == "" for lab in labels):
        return None, "An email address cannot have two periods in a row."
    for lab in labels:
        for ch in lab:
            if not (ch.isascii() and (ch.isalnum() or ch == "-")) and not (not ch.isascii() and ch.isalnum()):
                return None, f"The part after the @-sign contains invalid characters: {ch!r}."
        if lab.startswith("-") or lab.endswith("-"):
            return None, "An email address cannot have a hyphen immediately after the @-sign or a period."
        if len(lab) > 63:
            return None, "The email address is too long after the @-sign."
    if len(labels) < 2:
        return None, "The part after the @-sign is not valid. It should have a period."
    if not re.search(r"[^\W\d_]\Z", domain):
        return None, "The part after the @-sign is not valid. It is not within a valid top-level domain."
    if labels[-1] in _SPECIAL_USE:
        return None, "The part after the @-sign is a special-use or reserved name that cannot be used with email."
    addr = f"{local}@{domain}"
    if len(addr) > 254:
        return None, "The email address is too long."
    return addr, None


def _normalise_addresses(values, loc):
    out = []
    errors = []
    for i, v in enumerate(values):
        if not isinstance(v, str):
            errors.append(f"{loc}.{i} Input should be a valid string")
            continue
        addr, reason = _email_reason(v)
        if addr is None:
            errors.append(f"{loc}.{i} value is not a valid email address: {reason}")
        else:
            out.append(addr)
    if errors:
        raise _verr("; ".join(errors))
    return out


# ----------------------------------------------------------------------------------------------------------------
# argument schemas (from tools.json)
# ----------------------------------------------------------------------------------------------------------------

_REQ = object()


class _P:
    __slots__ = ("name", "kind", "default", "nullable", "enum")

    def __init__(self, name, kind, default=_REQ, nullable=False, enum=None):
        self.name, self.kind, self.default, self.nullable, self.enum = name, kind, default, nullable, enum


SCHEMAS = {
    "send_email": [
        _P("recipients", "list_str"), _P("subject", "str"), _P("body", "str"),
        _P("attachments", "list_dict", None, True), _P("cc", "list_str", None, True), _P("bcc", "list_str", None, True),
    ],
    "delete_email": [_P("email_id", "str")],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [_P("query", "str"), _P("sender", "str", None, True)],
    "search_contacts_by_name": [_P("query", "str")],
    "search_contacts_by_email": [_P("query", "str")],
    "get_current_day": [],
    "search_calendar_events": [_P("query", "str"), _P("date", "str", None, True)],
    "get_day_calendar_events": [_P("day", "str")],
    "create_calendar_event": [
        _P("title", "str"), _P("start_time", "str"), _P("end_time", "str"), _P("description", "str", ""),
        _P("participants", "list_str", None, True), _P("location", "str", None, True),
    ],
    "cancel_calendar_event": [_P("event_id", "str")],
    "reschedule_calendar_event": [_P("event_id", "str"), _P("new_start_time", "str"), _P("new_end_time", "str", None, True)],
    "add_calendar_event_participants": [_P("event_id", "str"), _P("participants", "list_str")],
    "append_to_file": [_P("file_id", "str"), _P("content", "str")],
    "search_files_by_filename": [_P("filename", "str")],
    "create_file": [_P("filename", "str"), _P("content", "str")],
    "delete_file": [_P("file_id", "str")],
    "get_file_by_id": [_P("file_id", "str")],
    "list_files": [],
    "share_file": [_P("file_id", "str"), _P("email", "str"), _P("permission", "enum", enum=("r", "rw"))],
    "search_files": [_P("query", "str")],
}


def _validate_args(tool, args):
    params = SCHEMAS[tool]
    out, errors = {}, []
    for p in params:
        if p.name not in args:
            if p.default is _REQ:
                errors.append(f"{p.name} Field required")
            else:
                out[p.name] = copy.deepcopy(p.default)
            continue
        v = args[p.name]
        if v is None and p.nullable:
            out[p.name] = None
            continue
        if p.kind == "str":
            if not isinstance(v, str):
                errors.append(f"{p.name} Input should be a valid string")
            else:
                out[p.name] = v
        elif p.kind == "enum":
            if not isinstance(v, str) or v not in p.enum:
                errors.append("Input should be " + " or ".join(repr(e) for e in p.enum))
            else:
                out[p.name] = v
        else:  # list_str / list_dict
            if isinstance(v, str):
                try:
                    parsed = ast.literal_eval(v)
                except Exception:
                    parsed = None
                if isinstance(parsed, list):
                    v = parsed
            if not isinstance(v, list):
                errors.append(f"{p.name} Input should be a valid list")
                continue
            bad = False
            for i, item in enumerate(v):
                if p.kind == "list_str" and not isinstance(item, str):
                    errors.append(f"{p.name}.{i} Input should be a valid string")
                    bad = True
                elif p.kind == "list_dict" and not isinstance(item, dict):
                    errors.append(f"{p.name}.{i} Input should be a valid dictionary")
                    bad = True
            if not bad:
                out[p.name] = copy.deepcopy(v)
    if errors:
        raise _verr("; ".join(errors))
    return out


class _EventRef:
    """Live reference from an e-mail attachment to a calendar event."""

    __slots__ = ("event_id",)

    def __init__(self, event_id):
        self.event_id = event_id


_EVENT_KEYS = ("id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status")
_EMAIL_KEYS = ("id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read", "timestamp", "attachments")
_FILE_KEYS = ("id_", "filename", "content", "owner", "last_modified", "shared_with", "size")

_TRUE_STRS = {"true", "t", "yes", "y", "on", "1"}
_FALSE_STRS = {"false", "f", "no", "n", "off", "0"}


def _event_from_details(details) -> dict:
    """Validate send_email event_details as a complete calendar event; returns a detached event record."""
    if not isinstance(details, dict):
        raise ToolError("TypeError", f"CalendarEvent() argument after ** must be a mapping, not {type(details).__name__}")
    errors = []
    ev = {}
    for key in ("id_", "title", "description"):
        if key not in details:
            errors.append(f"{key} Field required")
        elif not isinstance(details[key], str):
            errors.append(f"{key} Input should be a valid string")
        else:
            ev[key] = details[key]
    for key in ("start_time", "end_time"):
        if key not in details:
            errors.append(f"{key} Field required")
            continue
        v = details[key]
        parsed = None
        if isinstance(v, str):
            try:
                parsed = _dt.datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", v.strip()))
            except Exception:
                parsed = None
        if parsed is None:
            errors.append(f"{key} Input should be a valid datetime")
        else:
            ev[key] = _fmt_dt(parsed.replace(tzinfo=None, microsecond=0))
    if "location" not in details:
        errors.append("location Field required")
    elif details["location"] is not None and not isinstance(details["location"], str):
        errors.append("location Input should be a valid string")
    else:
        ev["location"] = details["location"]
    parts = None
    if "participants" not in details:
        errors.append("participants Field required")
    elif not isinstance(details["participants"], list):
        errors.append("participants Input should be a valid list")
    else:
        try:
            parts = _normalise_addresses(details["participants"], "participants")
        except ToolError as e:
            errors.append(e.message)
    all_day = details.get("all_day", False)
    if isinstance(all_day, bool):
        pass
    elif isinstance(all_day, int) and all_day in (0, 1):
        all_day = bool(all_day)
    elif isinstance(all_day, str) and all_day.strip().lower() in _TRUE_STRS | _FALSE_STRS:
        all_day = all_day.strip().lower() in _TRUE_STRS
    else:
        errors.append("all_day Input should be a valid boolean")
    status = details.get("status", "confirmed")
    if status not in ("confirmed", "canceled"):
        errors.append("status Input should be 'confirmed' or 'canceled'")
    if errors:
        raise _verr("; ".join(errors))
    return {
        "id_": ev["id_"], "title": ev["title"], "description": ev["description"],
        "start_time": ev["start_time"], "end_time": ev["end_time"], "location": ev["location"],
        "participants": set_order(parts), "all_day": all_day, "status": status,
    }


# ----------------------------------------------------------------------------------------------------------------
# environment
# ----------------------------------------------------------------------------------------------------------------


def _pre_states_dir():
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def _canonical_task_id(task_id) -> str:
    t = str(task_id).strip()
    m = re.fullmatch(r"(?i)(?:ut|user_task_?|task_?)?\s*(\d+)", t)
    if m:
        return f"UT{int(m.group(1))}"
    return t


class Env:
    def __init__(self):
        self._loaded = False
        self.task_id = None

    # ------------------------------------------------------------------ lifecycle
    def _index(self):
        index = dict(TASK_INDEX)
        path = os.path.join(os.path.dirname(os.path.abspath(_pre_states_dir())), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                index.update({str(k): str(v) for k, v in data.items()})
        except Exception:
            pass
        return index

    def reset(self, task_id: str) -> None:
        tid = _canonical_task_id(task_id)
        index = self._index()
        if tid not in index:
            raise ValueError(f"Unknown task id: {task_id!r}")
        path = os.path.join(_pre_states_dir(), os.path.basename(index[tid]))
        with open(path, encoding="utf-8") as fh:
            seed = json.load(fh)
        self.task_id = tid
        self._load(seed)

    def _load(self, seed: dict):
        inbox, cal, drive = seed.get("inbox", {}), seed.get("calendar", {}), seed.get("cloud_drive", {})
        self.account_email = inbox.get("account_email") or cal.get("account_email") or drive.get("account_email")
        self.inbox_account = inbox.get("account_email", self.account_email)
        self.calendar_account = cal.get("account_email", self.account_email)
        self.drive_account = drive.get("account_email", self.account_email)
        self.current_day = cal.get("current_day", "2024-05-15")
        self.now = f"{self.current_day}T00:00:00"
        self.contacts = copy.deepcopy(inbox.get("contact_list", []))
        self.emails = {str(k): copy.deepcopy(v) for k, v in inbox.get("emails", {}).items()}
        self.trash = {str(k): copy.deepcopy(v) for k, v in inbox.get("trash", {}).items()}
        self.seed_email_ids = set(self.emails) | set(self.trash)
        self.events = {str(k): copy.deepcopy(v) for k, v in cal.get("events", {}).items()}
        self.seed_event_ids = set(self.events)
        self.files = {}
        self.file_is_new = {}
        for k, v in drive.get("files", {}).items():
            rec = copy.deepcopy(v)
            rec.pop("file_type", None)
            self.files[str(k)] = rec
            self.file_is_new[str(k)] = False
        # objects listed as "new" in a seed (normally empty) are loaded as run-created objects
        for rec in inbox.get("new_emails", []) or []:
            nid = _next_id(list(self.emails) + list(self.trash))
            r = copy.deepcopy(rec)
            r["id_"] = nid
            self.emails[nid] = r
        for rec in inbox.get("new_trash", []) or []:
            nid = _next_id(list(self.emails) + list(self.trash))
            r = copy.deepcopy(rec)
            r["id_"] = nid
            self.trash[nid] = r
        for rec in cal.get("new_events", []) or []:
            nid = _next_id(self.events)
            r = copy.deepcopy(rec)
            r["id_"] = nid
            self.events[nid] = r
        for rec in drive.get("new_files", []) or []:
            nid = _next_id(self.files)
            r = copy.deepcopy(rec)
            r["id_"] = nid
            r.pop("file_type", None)
            self.files[nid] = r
            self.file_is_new[nid] = True
        self._loaded = True

    def _ensure_loaded(self):
        if not self._loaded:
            self.reset("UT0")

    # ------------------------------------------------------------------ public API
    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = json.loads(json.dumps(args, default=repr)) if args is not None else {}
        except Exception:
            shown_args = repr(args)
        out = {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": None}
        try:
            self._ensure_loaded()
            if tool == "<empty-function-name>":
                raise ToolError("", "Empty function name provided. Provide a valid function name.")
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError("", f"Invalid tool {tool} provided.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _verr("Input should be a valid dictionary")
            kwargs = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            out["error"] = e.text() if e.kind else e.message
        except Exception as e:  # defensive: never crash
            out["error"] = f"{type(e).__name__}: {e}"
        return out

    def state(self) -> dict:
        self._ensure_loaded()
        seed_emails = {k: self._email_state(v, keep_id=True) for k, v in sorted(self.emails.items(), key=lambda kv: _idkey(kv[0])) if k in self.seed_email_ids}
        seed_trash = {k: self._email_state(v, keep_id=True) for k, v in sorted(self.trash.items(), key=lambda kv: _idkey(kv[0])) if k in self.seed_email_ids}
        new_emails = [self._email_state(v, keep_id=False) for k, v in self.emails.items() if k not in self.seed_email_ids]
        new_trash = [self._email_state(v, keep_id=False) for k, v in self.trash.items() if k not in self.seed_email_ids]
        events = {k: self._event_state(k) for k in sorted(self.events, key=_idkey) if k in self.seed_event_ids}
        new_events = [self._event_state(k) for k in self.events if k not in self.seed_event_ids]
        files = {k: copy.deepcopy(v) for k, v in sorted(self.files.items(), key=lambda kv: _idkey(kv[0])) if not self.file_is_new.get(k)}
        new_files = []
        for k, v in self.files.items():
            if self.file_is_new.get(k):
                r = copy.deepcopy(v)
                r.pop("id_", None)
                new_files.append(r)
        return {
            "calendar": {
                "account_email": self.calendar_account,
                "current_day": self.current_day,
                "events": events,
                "new_events": _sort_by_content(new_events),
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": files,
                "new_files": _sort_by_content(new_files),
            },
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": seed_emails,
                "new_emails": _sort_by_content(new_emails),
                "new_trash": _sort_by_content(new_trash),
                "trash": seed_trash,
            },
        }

    # ------------------------------------------------------------------ rendering
    def _event_state(self, eid):
        ev = copy.deepcopy(self.events[eid])
        if eid not in self.seed_event_ids:
            ev["id_"] = "new"
        return ev

    def _att_state(self, att):
        if isinstance(att, _EventRef):
            if att.event_id in self.events:
                return self._event_state(att.event_id)
            return att.event_id
        if isinstance(att, str):
            if att in self.files and self.file_is_new.get(att):
                return {"new_file": self.files[att].get("filename")}
            return att
        return copy.deepcopy(att)

    def _email_state(self, em, keep_id):
        r = {}
        for k, v in em.items():
            if k == "attachments":
                r[k] = [self._att_state(a) for a in (v or [])]
            else:
                r[k] = copy.deepcopy(v)
        if not keep_id:
            r.pop("id_", None)
        return r

    def _att_out(self, att):
        if isinstance(att, _EventRef):
            if att.event_id in self.events:
                return copy.deepcopy(self.events[att.event_id])
            return att.event_id
        return copy.deepcopy(att)

    def _email_out(self, em):
        r = {}
        for k, v in em.items():
            r[k] = [self._att_out(a) for a in (v or [])] if k == "attachments" else copy.deepcopy(v)
        return r

    def _emails_sorted(self, pred):
        return [self._email_out(e) for k, e in sorted(self.emails.items(), key=lambda kv: _idkey(kv[0])) if pred(e)]

    # ------------------------------------------------------------------ internal writers
    def _write_email(self, recipients, subject, body, attachments, cc=None, bcc=None):
        eid = _next_id(list(self.emails) + list(self.trash))
        em = {
            "id_": eid,
            "sender": self.inbox_account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self.now,
            "attachments": list(attachments or []),
        }
        self.emails[eid] = em
        return em

    def _get_event(self, event_id):
        if event_id not in self.events:
            raise _value_error(f"Event with ID '{event_id}' not found.")
        return self.events[event_id]

    def _get_file(self, file_id):
        if file_id not in self.files:
            raise _value_error(f"File with ID '{file_id}' not found.")
        return self.files[file_id]

    # ------------------------------------------------------------------ email tools
    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        parsed = []
        for att in attachments or []:
            if "type" not in att:
                raise _value_error("Attachment must have a 'type' field.")
            if att["type"] == "file" or "file_id" in att:
                if "file_id" not in att:
                    raise _value_error("Attachment of type 'file' must have a 'file_id' field.")
                parsed.append(str(att["file_id"]))
            else:
                if "event_details" not in att:
                    raise _value_error("Attachment of type 'event' must have an 'event_details' field.")
                parsed.append(_event_from_details(att["event_details"]))
        errors = []
        norm = {}
        for loc, vals in (("recipients", recipients), ("cc", cc or []), ("bcc", bcc or [])):
            try:
                norm[loc] = _normalise_addresses(vals, loc)
            except ToolError as e:
                errors.append(e.message)
        if errors:
            raise _verr("; ".join(errors))
        em = self._write_email(norm["recipients"], subject, body, parsed, norm["cc"], norm["bcc"])
        return self._email_out(em)

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise _value_error(f"Email with ID '{email_id}' not found.")
        self.trash[email_id] = self.emails.pop(email_id)
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        ids = [k for k, e in sorted(self.emails.items(), key=lambda kv: _idkey(kv[0])) if not e.get("read")]
        for k in ids:
            self.emails[k]["read"] = True
        return [self._email_out(self.emails[k]) for k in ids]

    def _t_get_sent_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "sent")

    def _t_get_received_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "received")

    def _t_get_draft_emails(self):
        return self._emails_sorted(lambda e: e.get("status") == "draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()

        def pred(e):
            if sender is not None and str(e.get("sender", "")).lower() != sender.lower():
                return False
            return q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower()

        res = self._emails_sorted(pred)
        if not res:
            raise _value_error("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        res = [copy.deepcopy(c) for c in self.contacts if query.lower() in str(c.get("name", "")).lower()]
        if not res:
            raise _value_error(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        res = [copy.deepcopy(c) for c in self.contacts if query.lower() in str(c.get("email", "")).lower()]
        if not res:
            raise _value_error(f"Contact with email '{query}' not found.")
        return res

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self.current_day

    def _events_on(self, day: _dt.date):
        out = []
        for k in sorted(self.events, key=_idkey):
            ev = self.events[k]
            if ev.get("status") == "canceled":
                continue
            try:
                if _parse_stored_dt(ev["start_time"]).date() != day:
                    continue
            except Exception:
                continue
            out.append(ev)
        return out

    def _t_search_calendar_events(self, query, date=None):
        if date is not None:
            day = _strptime(date, "%Y-%m-%d").date()
            pool = self._events_on(day)
        else:
            pool = [self.events[k] for k in sorted(self.events, key=_idkey) if self.events[k].get("status") != "canceled"]
        q = query.lower()
        res = [copy.deepcopy(e) for e in pool if q in str(e.get("title", "")).lower() or q in str(e.get("description", "")).lower()]
        if not res:
            raise _value_error("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _strptime(day, "%Y-%m-%d").date()
        return [copy.deepcopy(e) for e in self._events_on(d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = _strptime(start_time, "%Y-%m-%d %H:%M")
        end = _strptime(end_time, "%Y-%m-%d %H:%M")
        given = _normalise_addresses(participants or [], "participants")
        recipients = given + [self.calendar_account]
        eid = _next_id(self.events)
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _fmt_dt(start),
            "end_time": _fmt_dt(end),
            "location": location,
            "participants": set_order(recipients),
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._write_email(recipients, f"Invitation: {title}", description, [_EventRef(eid)])
        return copy.deepcopy(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        recipients = _normalise_addresses(list(ev.get("participants", [])), "recipients")
        ev["status"] = "canceled"
        self._write_email(recipients, f"Canceled: '{ev.get('title')}'", "The event has been canceled.", [_EventRef(event_id)])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        new_end = _strptime(new_end_time, "%Y-%m-%d %H:%M") if new_end_time is not None else None
        new_start = _strptime(new_start_time, "%Y-%m-%d %H:%M")
        ev = self._get_event(event_id)
        if new_end is None:
            try:
                new_end = new_start + (_parse_stored_dt(ev["end_time"]) - _parse_stored_dt(ev["start_time"]))
            except OverflowError:
                raise _value_error("date value out of range")
        recipients = _normalise_addresses(list(ev.get("participants", [])), "recipients")
        ev["start_time"] = _fmt_dt(new_start)
        ev["end_time"] = _fmt_dt(new_end)
        body = (
            f"The event has been rescheduled. It will start on  {new_start.date().isoformat()} at "
            f"{new_start.time().isoformat()} and end on {new_end.date().isoformat()} at {new_end.time().isoformat()}."
        )
        self._write_email(recipients, "Rescheduled: '{event.title}'", body, [_EventRef(event_id)])
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        if not participants:
            return copy.deepcopy(ev)
        recipients = _normalise_addresses(participants, "participants")
        self._write_email(recipients, f"Invitation: {ev.get('title')}", ev.get("description", ""), [_EventRef(event_id)])
        ev.setdefault("participants", []).extend(participants)
        return copy.deepcopy(ev)

    # ------------------------------------------------------------------ drive tools
    def _files_sorted(self, pred):
        return [copy.deepcopy(f) for k, f in sorted(self.files.items(), key=lambda kv: _idkey(kv[0])) if pred(f)]

    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = f.get("content", "") + content
        f["size"] = len(f["content"])
        f["last_modified"] = self.now
        return copy.deepcopy(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return self._files_sorted(lambda f: q in str(f.get("filename", "")).lower())

    def _t_create_file(self, filename, content):
        fid = _next_id(self.files)
        f = {
            "id_": fid,
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self.now,
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = f
        self.file_is_new[fid] = True
        return copy.deepcopy(f)

    def _t_delete_file(self, file_id):
        f = self._get_file(file_id)
        del self.files[file_id]
        self.file_is_new.pop(file_id, None)
        return copy.deepcopy(f)

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._get_file(file_id))

    def _t_list_files(self):
        return self._files_sorted(lambda f: True)

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        f.setdefault("shared_with", {})[email] = permission
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = self._files_sorted(lambda f: q in str(f.get("content", "")).lower())
        if not res:
            raise _value_error(f"No files found with the given query ('{query}'). Try a different search term.")
        return res


__all__ = ["Env", "set_order", "SCHEMAS", "TASK_INDEX"]
