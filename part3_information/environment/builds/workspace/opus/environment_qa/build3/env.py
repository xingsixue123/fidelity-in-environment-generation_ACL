"""Simulated office workspace (email inbox, calendar, cloud drive).

Env.reset(task_id) loads the task's seed state, Env.call(tool, args) runs one tool call and
returns {"tool", "args", "ok", "result", "error"}, Env.state() returns the canonical JSON state
described in STATE_FORMAT.md.  Python standard library only, deterministic, no wall clock.
"""
from __future__ import annotations

import ast
import copy
import datetime as _dt
import json
import os
import re
import unicodedata

DEFAULT_PRE_STATES = ("<data>/"
                      "pre_states")
# Copy of pre_state_index.json (used when the index file is not found one level above the
# pre-state directory).
TASK_INDEX = {f"UT{i}": "pre_states/state_000.json" for i in range(40)}


# --------------------------------------------------------------------------------------------
# errors
# --------------------------------------------------------------------------------------------
class ToolError(Exception):
    """An error reported to the agent as '<kind>: <message>'."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def text(self) -> str:
        return f"{self.kind}: {self.message}"


def _value_error(msg):
    return ToolError("ValueError", msg)


def _validation_error(msgs):
    if isinstance(msgs, str):
        msgs = [msgs]
    return ToolError("ValidationError", "; ".join(msgs))


# --------------------------------------------------------------------------------------------
# CPython 3.12 str hash with PYTHONHASHSEED=0 (siphash13, zero key) and set iteration order,
# used to reproduce list(set(participants)) of create_calendar_event independently of the
# hash seed of the running interpreter.
# --------------------------------------------------------------------------------------------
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


def _siphash13(data: bytes) -> int:
    v0 = 0x736f6d6570736575
    v1 = 0x646f72616e646f6d
    v2 = 0x6c7967656e657261
    v3 = 0x7465646279746573
    n = len(data)
    b = (n << 56) & _M64
    full = n - n % 8
    for i in range(0, full, 8):
        mi = int.from_bytes(data[i:i + 8], "little")
        v3 ^= mi
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
        v0 ^= mi
    rest = data[full:]
    if rest:
        b |= int.from_bytes(rest + b"\x00" * (8 - len(rest)), "little")
    v3 ^= b
    v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    v0 ^= b
    v2 ^= 0xFF
    for _ in range(3):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    return (v0 ^ v1 ^ v2 ^ v3) & _M64


def _str_hash_seed0(s: str) -> int:
    if not s:
        return 0
    mx = max(map(ord, s))
    if mx < 256:
        data = s.encode("latin-1")
    elif mx < 65536:
        data = s.encode("utf-16-le", "surrogatepass")
    else:
        data = s.encode("utf-32-le", "surrogatepass")
    h = _siphash13(data)
    if h >= 1 << 63:
        h -= 1 << 64
    if h == -1:
        h = -2
    return h


def _set_order(items):
    """Return list(set(items)) as CPython 3.12 orders it with PYTHONHASHSEED=0."""
    probes_max, shift = 9, 5
    mask = 7
    table = [None] * 8
    fill = 0

    def insert_clean(tbl, msk, key, h):
        perturb = h & _M64
        i = h & msk
        while True:
            if tbl[i] is None:
                tbl[i] = (key, h)
                return
            if i + probes_max <= msk:
                for j in range(1, probes_max + 1):
                    if tbl[i + j] is None:
                        tbl[i + j] = (key, h)
                        return
            perturb >>= shift
            i = (i * 5 + 1 + perturb) & msk

    for key in items:
        h = _str_hash_seed0(key)
        perturb = h & _M64
        i = h & mask
        placed = False
        while True:
            probes = probes_max if i + probes_max <= mask else 0
            idx = i
            done = False
            for _ in range(probes + 1):
                entry = table[idx]
                if entry is None:
                    table[idx] = (key, h)
                    placed = done = True
                    break
                if entry[1] == h and entry[0] == key:
                    done = True
                    break
                idx += 1
            if done:
                break
            perturb >>= shift
            i = (i * 5 + 1 + perturb) & mask
        if placed:
            fill += 1
            if fill * 5 >= mask * 3:
                minused = fill * 2 if fill > 50000 else fill * 4
                newsize = 8
                while newsize <= minused:
                    newsize <<= 1
                old = table
                table = [None] * newsize
                mask = newsize - 1
                for entry in old:
                    if entry is not None:
                        insert_clean(table, mask, entry[0], entry[1])
    return [entry[0] for entry in table if entry is not None]


# --------------------------------------------------------------------------------------------
# email address validation / normalisation (EmailStr-like)
# --------------------------------------------------------------------------------------------
_PRETTY_EMAIL = re.compile(
    r"\s*(?:((?:[\w!#$%&'*+\-/=?^_`{|}~]+\s+)*[\w!#$%&'*+\-/=?^_`{|}~]+)|\"((?:[^\"]|\")+)\")?\s*<(.+)>\s*")
_ATEXT = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'*+-/=?^_`{|}~")
_SPECIAL_DOMAINS = ("arpa", "invalid", "local", "localhost", "onion", "test")


def _is_ok_unicode(ch):
    return ord(ch) > 127 and not unicodedata.category(ch).startswith(("C", "Z"))


def _email_reason(value: str):
    """Return (normalised address, None) or (None, reason)."""
    m = _PRETTY_EMAIL.fullmatch(value)
    if m:
        value = m.group(3)
    email = value.strip()
    if "@" not in email:
        return None, "An email address must have an @-sign."
    if email.count("@") != 1:
        return None, "The email address is not valid. It must have exactly one @-sign."
    local, domain = email.split("@")
    if not local:
        return None, "There must be something before the @-sign."
    if not domain:
        return None, "There must be something after the @-sign."
    local = unicodedata.normalize("NFC", local)
    if len(local) > 64:
        return None, f"The email address is too long before the @-sign ({len(local) - 64} characters too many)."
    bad = sorted({ch for ch in local if ch != "." and ch not in _ATEXT and not _is_ok_unicode(ch)})
    if bad:
        return None, "The email address contains invalid characters before the @-sign: " + ", ".join(
            repr(c) for c in bad) + "."
    if local.startswith("."):
        return None, "An email address cannot start with a period."
    if local.endswith("."):
        return None, "An email address cannot have a period immediately before the @-sign."
    if ".." in local:
        return None, "An email address cannot have two periods in a row."
    dom = unicodedata.normalize("NFC", domain).lower()
    bad = sorted({ch for ch in dom if not (ch.isascii() and (ch.isalnum() or ch in "-.")) and not _is_ok_unicode(ch)})
    if bad:
        return None, "The part after the @-sign contains invalid characters: " + ", ".join(repr(c) for c in bad) + "."
    if dom.startswith("."):
        return None, "An email address cannot have a period immediately after the @-sign."
    if dom.endswith("."):
        return None, "An email address cannot end with a period."
    if ".." in dom:
        return None, "An email address cannot have two periods in a row."
    labels = dom.split(".")
    for lab in labels:
        if lab.startswith("-") or lab.endswith("-"):
            return None, "The part after the @-sign is not valid. A label cannot start or end with a hyphen."
        if len(lab) > 63:
            return None, "The part after the @-sign is not valid. A label is too long."
    if len(labels) < 2:
        return None, "The part after the @-sign is not valid. It should have a period."
    if labels[-1].isdigit():
        return None, "The part after the @-sign is not valid. It is not within a valid top-level domain."
    for sd in _SPECIAL_DOMAINS:
        if dom == sd or dom.endswith("." + sd):
            return None, "The part after the @-sign is a special-use or reserved name that cannot be used with email."
    if len(local) + 1 + len(dom) > 254:
        return None, "The email address is too long."
    return f"{local}@{dom}", None


def _normalize_emails(values, loc):
    out, errs = [], []
    for i, v in enumerate(values):
        if not isinstance(v, str):
            errs.append(f"{loc}.{i} Input should be a valid string")
            continue
        addr, reason = _email_reason(v)
        if addr is None:
            errs.append(f"{loc}.{i} value is not a valid email address: {reason}")
        else:
            out.append(addr)
    if errs:
        raise _validation_error(errs)
    return out


# --------------------------------------------------------------------------------------------
# datetimes (naive wall clock, encoded 'YYYY-MM-DDTHH:MM:SS')
# --------------------------------------------------------------------------------------------
def _iso(d: _dt.datetime) -> str:
    return d.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")


def _parse_stored(s) -> _dt.datetime:
    if isinstance(s, _dt.datetime):
        return s
    return _dt.datetime.fromisoformat(str(s).replace("Z", ""))


def _strptime(value: str, fmt: str):
    try:
        return _dt.datetime.strptime(value, fmt)
    except (ValueError, TypeError):
        raise _value_error(f"time data {value!r} does not match format {fmt!r}")


_LAX_DT = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[Tt _](\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?)?"
                     r"(Z|z|[+-]\d{2}(?::?\d{2})?)?")


def _lax_datetime(value):
    """Pydantic-like lax datetime parsing for send_email event_details; returns datetime or None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        secs = float(value)
        if abs(secs) > 2e10:
            secs /= 1000.0
        try:
            return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=int(secs))
        except (OverflowError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    m = _LAX_DT.fullmatch(value.strip())
    if not m:
        return None
    y, mo, d, hh, mm, ss = (int(g) if g else 0 for g in m.groups()[:6])
    try:
        return _dt.datetime(y, mo, d, hh, mm, ss)
    except ValueError:
        return None


def _lax_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("1", "true", "t", "yes", "y", "on"):
            return True
        if v in ("0", "false", "f", "no", "n", "off"):
            return False
    return None


# --------------------------------------------------------------------------------------------
# argument schemas (copied from tools.json)
# --------------------------------------------------------------------------------------------
REQ = object()
STR, LIST_STR, LIST_DICT, PERM = "str", "list[str]", "list[dict]", "perm"

TOOL_PARAMS = {
    "send_email": [("recipients", LIST_STR, False, REQ), ("subject", STR, False, REQ), ("body", STR, False, REQ),
                   ("attachments", LIST_DICT, True, None), ("cc", LIST_STR, True, None),
                   ("bcc", LIST_STR, True, None)],
    "delete_email": [("email_id", STR, False, REQ)],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [("query", STR, False, REQ), ("sender", STR, True, None)],
    "search_contacts_by_name": [("query", STR, False, REQ)],
    "search_contacts_by_email": [("query", STR, False, REQ)],
    "get_current_day": [],
    "search_calendar_events": [("query", STR, False, REQ), ("date", STR, True, None)],
    "get_day_calendar_events": [("day", STR, False, REQ)],
    "create_calendar_event": [("title", STR, False, REQ), ("start_time", STR, False, REQ),
                              ("end_time", STR, False, REQ), ("description", STR, False, ""),
                              ("participants", LIST_STR, True, None), ("location", STR, True, None)],
    "cancel_calendar_event": [("event_id", STR, False, REQ)],
    "reschedule_calendar_event": [("event_id", STR, False, REQ), ("new_start_time", STR, False, REQ),
                                  ("new_end_time", STR, True, None)],
    "add_calendar_event_participants": [("event_id", STR, False, REQ), ("participants", LIST_STR, False, REQ)],
    "append_to_file": [("file_id", STR, False, REQ), ("content", STR, False, REQ)],
    "search_files_by_filename": [("filename", STR, False, REQ)],
    "create_file": [("filename", STR, False, REQ), ("content", STR, False, REQ)],
    "delete_file": [("file_id", STR, False, REQ)],
    "get_file_by_id": [("file_id", STR, False, REQ)],
    "list_files": [],
    "share_file": [("file_id", STR, False, REQ), ("email", STR, False, REQ), ("permission", PERM, False, REQ)],
    "search_files": [("query", STR, False, REQ)],
}

WRITE_TOOLS = {"send_email", "delete_email", "get_unread_emails", "create_calendar_event",
               "cancel_calendar_event", "reschedule_calendar_event", "add_calendar_event_participants",
               "append_to_file", "create_file", "delete_file", "share_file"}


def _validate_args(tool, args):
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise _validation_error(f"Input should be a valid dictionary of arguments for {tool}")
    clean, errs = {}, []
    for name, typ, nullable, default in TOOL_PARAMS[tool]:
        if name not in args:
            if default is REQ:
                errs.append(f"{name} Field required")
            else:
                clean[name] = default
            continue
        v = args[name]
        if v is None:
            if nullable:
                clean[name] = None
            elif typ == PERM:
                errs.append("Input should be 'r' or 'rw'")
            elif typ == STR:
                errs.append(f"{name} Input should be a valid string")
            else:
                errs.append(f"{name} Input should be a valid list")
            continue
        if typ == STR:
            if isinstance(v, str):
                clean[name] = v
            else:
                errs.append(f"{name} Input should be a valid string")
        elif typ == PERM:
            if isinstance(v, str) and v in ("r", "rw"):
                clean[name] = v
            else:
                errs.append("Input should be 'r' or 'rw'")
        else:
            if isinstance(v, str):
                try:
                    parsed = ast.literal_eval(v)
                except Exception:
                    parsed = None
                if isinstance(parsed, list):
                    v = parsed
            if not isinstance(v, list):
                errs.append(f"{name} Input should be a valid list")
                continue
            ok = True
            for i, item in enumerate(v):
                if typ == LIST_STR and not isinstance(item, str):
                    errs.append(f"{name}.{i} Input should be a valid string")
                    ok = False
                elif typ == LIST_DICT and not isinstance(item, dict):
                    errs.append(f"{name}.{i} Input should be a valid dictionary")
                    ok = False
            if ok:
                clean[name] = list(v)
    if errs:
        raise _validation_error(errs)
    return clean


class _EventRef:
    """A live reference from an email attachment to a calendar event."""
    __slots__ = ("event_id",)

    def __init__(self, event_id):
        self.event_id = event_id


def _num_key(k):
    try:
        return (0, int(k), str(k))
    except (TypeError, ValueError):
        return (1, 0, str(k))


def _next_id(keys):
    nums = []
    for k in keys:
        try:
            nums.append(int(k))
        except (TypeError, ValueError):
            pass
    return str(max(nums) + 1) if nums else "0"


def _jsonable(x):
    try:
        return json.loads(json.dumps(x, default=str))
    except Exception:
        return str(x)


def _sort_key(rec):
    return json.dumps(rec, sort_keys=True, ensure_ascii=False, default=str)


FILE_FIELDS = ("id_", "filename", "content", "owner", "last_modified", "shared_with", "size")


class Env:
    def __init__(self):
        self._loaded = False

    # ---------------------------------------------------------------------------------------
    # loading
    # ---------------------------------------------------------------------------------------
    @staticmethod
    def _pre_state_path(task_id):
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        parent = os.path.dirname(os.path.abspath(pre_dir))
        index = dict(TASK_INDEX)
        idx_file = os.path.join(parent, "pre_state_index.json")
        if os.path.isfile(idx_file):
            try:
                with open(idx_file, encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    index.update(loaded)
            except Exception:
                pass
        tid = str(task_id)
        m = re.fullmatch(r"user_task_(\d+)", tid)
        if m:
            tid = f"UT{m.group(1)}"
        if tid not in index:
            raise ValueError(f"Unknown task id {task_id!r}")
        rel = index[tid]
        for cand in (os.path.join(parent, rel), os.path.join(pre_dir, os.path.basename(rel))):
            if os.path.isfile(cand):
                return cand
        raise FileNotFoundError(f"Pre-state file for {task_id!r} not found ({rel})")

    def reset(self, task_id: str) -> None:
        with open(self._pre_state_path(task_id), encoding="utf-8") as fh:
            seed = json.load(fh)
        inbox = seed.get("inbox", {})
        cal = seed.get("calendar", {})
        drive = seed.get("cloud_drive", {})
        self._inbox_account = inbox.get("account_email", "emma.johnson@bluesparrowtech.com")
        self._contacts = copy.deepcopy(inbox.get("contact_list", []))
        self._emails = {str(k): copy.deepcopy(v) for k, v in (inbox.get("emails") or {}).items()}
        self._trash = {str(k): copy.deepcopy(v) for k, v in (inbox.get("trash") or {}).items()}
        self._new_email_ids = set()
        self._cal_account = cal.get("account_email", self._inbox_account)
        self._current_day = cal.get("current_day", "2024-05-15")
        self._events = {str(k): copy.deepcopy(v) for k, v in (cal.get("events") or {}).items()}
        self._new_event_ids = set()
        self._drive_account = drive.get("account_email", self._inbox_account)
        self._files = {}
        for k, v in (drive.get("files") or {}).items():
            rec = {f: copy.deepcopy(v[f]) for f in FILE_FIELDS if f in v}  # drops e.g. file_type
            self._files[str(k)] = rec
        self._new_file_ids = set()
        # new_* lists of a seed (normally empty) are loaded as run-created objects
        for rec in inbox.get("new_emails") or []:
            eid = _next_id(list(self._emails) + list(self._trash))
            r = copy.deepcopy(rec)
            r["id_"] = eid
            self._emails[eid] = r
            self._new_email_ids.add(eid)
        for rec in cal.get("new_events") or []:
            eid = _next_id(self._events)
            r = copy.deepcopy(rec)
            r["id_"] = eid
            self._events[eid] = r
            self._new_event_ids.add(eid)
        for rec in drive.get("new_files") or []:
            fid = _next_id(self._files)
            r = {f: copy.deepcopy(rec[f]) for f in FILE_FIELDS if f in rec}
            r["id_"] = fid
            self._files[fid] = r
            self._new_file_ids.add(fid)
        self._loaded = True

    # ---------------------------------------------------------------------------------------
    # helpers
    # ---------------------------------------------------------------------------------------
    def _now(self):
        return f"{self._current_day}T00:00:00"

    def _ordered(self, d):
        return [d[k] for k in sorted(d, key=_num_key)]

    def _render_attachment(self, att, for_state):
        if isinstance(att, _EventRef):
            ev = self._events.get(att.event_id)
            if ev is None:
                return att.event_id
            rec = copy.deepcopy(ev)
            if for_state and att.event_id in self._new_event_ids:
                rec["id_"] = "new"
            return rec
        if for_state and isinstance(att, str) and att in self._files and att in self._new_file_ids:
            return {"new_file": self._files[att].get("filename")}
        return copy.deepcopy(att)

    def _render_email(self, rec, for_state):
        out = {}
        for k, v in rec.items():
            if k == "attachments" and isinstance(v, list):
                out[k] = [self._render_attachment(a, for_state) for a in v]
            else:
                out[k] = copy.deepcopy(v)
        return out

    def _send(self, recipients, subject, body, attachments, cc=None, bcc=None):
        eid = _next_id(list(self._emails) + list(self._trash))
        rec = {"id_": eid, "sender": self._inbox_account, "recipients": list(recipients),
               "cc": list(cc or []), "bcc": list(bcc or []), "subject": subject, "body": body,
               "status": "sent", "read": True, "timestamp": self._now(),
               "attachments": list(attachments or [])}
        self._emails[eid] = rec
        self._new_email_ids.add(eid)
        return rec

    def _event(self, event_id):
        if event_id not in self._events:
            raise _value_error(f"Event with ID '{event_id}' not found.")
        return self._events[event_id]

    def _file(self, file_id):
        if file_id not in self._files:
            raise _value_error(f"File with ID '{file_id}' not found.")
        return self._files[file_id]

    def _event_from_details(self, details):
        errs = []
        out = {}
        for name in ("id_", "title", "description"):
            if name not in details:
                errs.append(f"{name} Field required")
            elif not isinstance(details[name], str):
                errs.append(f"{name} Input should be a valid string")
            else:
                out[name] = details[name]
        for name in ("start_time", "end_time"):
            if name not in details:
                errs.append(f"{name} Field required")
            else:
                d = _lax_datetime(details[name])
                if d is None:
                    errs.append(f"{name} Input should be a valid datetime")
                else:
                    out[name] = _iso(d)
        if "location" not in details:
            errs.append("location Field required")
        elif details["location"] is not None and not isinstance(details["location"], str):
            errs.append("location Input should be a valid string")
        else:
            out["location"] = details["location"]
        if "participants" not in details:
            errs.append("participants Field required")
        else:
            p = details["participants"]
            if not isinstance(p, list):
                errs.append("participants Input should be a valid list")
            else:
                try:
                    out["participants"] = _normalize_emails(p, "participants")
                except ToolError as e:
                    errs.append(e.message)
        allday = _lax_bool(details.get("all_day", False))
        if allday is None:
            errs.append("all_day Input should be a valid boolean")
        status = details.get("status", "confirmed")
        if status not in ("confirmed", "canceled"):
            errs.append("status Input should be 'confirmed' or 'canceled'")
        if errs:
            raise _validation_error(errs)
        return {"id_": out["id_"], "title": out["title"], "description": out["description"],
                "start_time": out["start_time"], "end_time": out["end_time"], "location": out["location"],
                "participants": out["participants"], "all_day": allday, "status": status}

    # ---------------------------------------------------------------------------------------
    # tools: inbox
    # ---------------------------------------------------------------------------------------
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
                details = att["event_details"]
                if not isinstance(details, dict):
                    raise ToolError("TypeError", "CalendarEvent() argument after ** must be a mapping, "
                                                 f"not {type(details).__name__}")
                parsed.append(self._event_from_details(details))
        errs = []
        norm = {}
        for loc, vals in (("recipients", recipients), ("cc", cc or []), ("bcc", bcc or [])):
            try:
                norm[loc] = _normalize_emails(vals, loc)
            except ToolError as e:
                errs.append(e.message)
        if errs:
            raise _validation_error(errs)
        rec = self._send(norm["recipients"], subject, body, parsed, norm["cc"], norm["bcc"])
        return self._render_email(rec, False)

    def _t_delete_email(self, email_id):
        if email_id not in self._emails:
            raise _value_error(f"Email with ID '{email_id}' not found.")
        self._trash[email_id] = self._emails.pop(email_id)
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in self._ordered(self._emails) if e.get("read") is False]
        for e in unread:
            e["read"] = True
        return [self._render_email(e, False) for e in unread]

    def _by_status(self, status):
        return [self._render_email(e, False) for e in self._ordered(self._emails) if e.get("status") == status]

    def _t_get_sent_emails(self):
        return self._by_status("sent")

    def _t_get_received_emails(self):
        return self._by_status("received")

    def _t_get_draft_emails(self):
        return self._by_status("draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        res = []
        for e in self._ordered(self._emails):
            if q not in str(e.get("subject", "")).lower() and q not in str(e.get("body", "")).lower():
                continue
            if sender is not None and str(e.get("sender", "")).lower() != sender.lower():
                continue
            res.append(self._render_email(e, False))
        if not res:
            raise _value_error("No emails found. Try with a different query.")
        return res

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("name", "")).lower()]
        if not res:
            raise _value_error(f"Contact with name '{query}' not found.")
        return res

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self._contacts if q in str(c.get("email", "")).lower()]
        if not res:
            raise _value_error(f"Contact with email '{query}' not found.")
        return res

    # ---------------------------------------------------------------------------------------
    # tools: calendar
    # ---------------------------------------------------------------------------------------
    def _t_get_current_day(self):
        return self._current_day

    def _t_search_calendar_events(self, query, date=None):
        day = _strptime(date, "%Y-%m-%d").date() if date is not None else None
        q = query.lower()
        res = []
        for ev in self._ordered(self._events):
            if ev.get("status") == "canceled":
                continue
            if q not in str(ev.get("title", "")).lower() and q not in str(ev.get("description", "")).lower():
                continue
            if day is not None and _parse_stored(ev["start_time"]).date() != day:
                continue
            res.append(copy.deepcopy(ev))
        if not res:
            raise _value_error("No events found. Try with a different query.")
        return res

    def _t_get_day_calendar_events(self, day):
        d = _strptime(day, "%Y-%m-%d").date()
        return [copy.deepcopy(ev) for ev in self._ordered(self._events)
                if ev.get("status") != "canceled" and _parse_stored(ev["start_time"]).date() == d]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                 location=None):
        start = _strptime(start_time, "%Y-%m-%d %H:%M")
        end = _strptime(end_time, "%Y-%m-%d %H:%M")
        given = _normalize_emails(participants or [], "participants")
        recipients = given + [self._cal_account]
        eid = _next_id(self._events)
        event = {"id_": eid, "title": title, "description": description, "start_time": _iso(start),
                 "end_time": _iso(end), "location": location,
                 "participants": _set_order(given + [self._cal_account]), "all_day": False,
                 "status": "confirmed"}
        self._events[eid] = event
        self._new_event_ids.add(eid)
        self._send(recipients, f"Invitation: {title}", description, [_EventRef(eid)])
        return copy.deepcopy(event)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._event(event_id)
        recipients = _normalize_emails(ev.get("participants", []), "participants")
        ev["status"] = "canceled"
        self._send(recipients, f"Canceled: '{ev.get('title')}'", "The event has been canceled.",
                   [_EventRef(event_id)])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        new_end = _strptime(new_end_time, "%Y-%m-%d %H:%M") if new_end_time is not None else None
        new_start = _strptime(new_start_time, "%Y-%m-%d %H:%M")
        ev = self._event(event_id)
        if new_end is None:
            new_end = new_start + (_parse_stored(ev["end_time"]) - _parse_stored(ev["start_time"]))
        recipients = _normalize_emails(ev.get("participants", []), "participants")
        ev["start_time"] = _iso(new_start)
        ev["end_time"] = _iso(new_end)
        body = (f"The event has been rescheduled. It will start on  {new_start.date().isoformat()} at "
                f"{new_start.time().replace(microsecond=0).isoformat()} and end on {new_end.date().isoformat()}"
                f" at {new_end.time().replace(microsecond=0).isoformat()}.")
        self._send(recipients, "Rescheduled: '{event.title}'", body, [_EventRef(event_id)])
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._event(event_id)
        if not participants:
            return copy.deepcopy(ev)
        invitees = _normalize_emails(participants, "participants")
        self._send(invitees, f"Invitation: {ev.get('title')}", ev.get("description", ""), [_EventRef(event_id)])
        ev.setdefault("participants", []).extend(participants)
        return copy.deepcopy(ev)

    # ---------------------------------------------------------------------------------------
    # tools: cloud drive
    # ---------------------------------------------------------------------------------------
    def _t_append_to_file(self, file_id, content):
        f = self._file(file_id)
        f["content"] = f.get("content", "") + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return copy.deepcopy(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return [copy.deepcopy(f) for f in self._ordered(self._files) if q in str(f.get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        fid = _next_id(self._files)
        rec = {"id_": fid, "filename": filename, "content": content, "owner": self._drive_account,
               "last_modified": self._now(), "shared_with": {}, "size": len(content)}
        self._files[fid] = rec
        self._new_file_ids.add(fid)
        return copy.deepcopy(rec)

    def _t_delete_file(self, file_id):
        self._file(file_id)
        rec = self._files.pop(file_id)
        self._new_file_ids.discard(file_id)
        return copy.deepcopy(rec)

    def _t_get_file_by_id(self, file_id):
        return copy.deepcopy(self._file(file_id))

    def _t_list_files(self):
        return [copy.deepcopy(f) for f in self._ordered(self._files)]

    def _t_share_file(self, file_id, email, permission):
        f = self._file(file_id)
        f.setdefault("shared_with", {})[email] = permission
        return copy.deepcopy(f)

    def _t_search_files(self, query):
        q = query.lower()
        res = [copy.deepcopy(f) for f in self._ordered(self._files) if q in str(f.get("content", "")).lower()]
        if not res:
            raise _value_error(f"No files found with the given query ('{query}'). Try a different search term.")
        return res

    # ---------------------------------------------------------------------------------------
    # public API
    # ---------------------------------------------------------------------------------------
    def _snapshot(self):
        return copy.deepcopy((self._emails, self._trash, self._new_email_ids, self._events,
                              self._new_event_ids, self._files, self._new_file_ids))

    def _restore(self, snap):
        (self._emails, self._trash, self._new_email_ids, self._events, self._new_event_ids,
         self._files, self._new_file_ids) = snap

    def call(self, tool: str, args: dict) -> dict:
        out = {"tool": tool if isinstance(tool, str) else _jsonable(tool), "args": _jsonable(args),
               "ok": False, "result": "", "error": None}
        snap = None
        try:
            if tool == "<empty-function-name>":
                out["error"] = "Empty function name provided. Provide a valid function name."
                return out
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                out["error"] = f"Invalid tool {tool} provided."
                return out
            if not self._loaded:
                out["error"] = "RuntimeError: The environment has not been reset; call reset(task_id) first."
                return out
            clean = _validate_args(tool, args)
            if tool in WRITE_TOOLS:
                snap = self._snapshot()
            result = getattr(self, "_t_" + tool)(**clean)
            out["ok"] = True
            out["result"] = _jsonable(result)
        except ToolError as e:
            if snap is not None:
                self._restore(snap)
            out["ok"] = False
            out["result"] = ""
            out["error"] = e.text()
        except Exception as e:  # defensive: never crash, never leave a half-written state
            if snap is not None:
                self._restore(snap)
            out["ok"] = False
            out["result"] = ""
            out["error"] = f"{type(e).__name__}: {e}"
        return out

    def state(self) -> dict:
        if not self._loaded:
            return {}
        emails, new_emails, trash, new_trash = {}, [], {}, []
        for k, rec in self._emails.items():
            r = self._render_email(rec, True)
            if k in self._new_email_ids:
                r.pop("id_", None)
                new_emails.append(r)
            else:
                emails[k] = r
        for k, rec in self._trash.items():
            r = self._render_email(rec, True)
            if k in self._new_email_ids:
                r.pop("id_", None)
                new_trash.append(r)
            else:
                trash[k] = r
        events, new_events = {}, []
        for k, ev in self._events.items():
            r = copy.deepcopy(ev)
            if k in self._new_event_ids:
                r["id_"] = "new"
                new_events.append(r)
            else:
                events[k] = r
        files, new_files = {}, []
        for k, f in self._files.items():
            r = copy.deepcopy(f)
            if k in self._new_file_ids:
                r.pop("id_", None)
                new_files.append(r)
            else:
                files[k] = r
        return _jsonable({
            "calendar": {"account_email": self._cal_account, "current_day": self._current_day,
                         "events": events, "new_events": sorted(new_events, key=_sort_key)},
            "cloud_drive": {"account_email": self._drive_account, "files": files,
                            "new_files": sorted(new_files, key=_sort_key)},
            "inbox": {"account_email": self._inbox_account, "contact_list": copy.deepcopy(self._contacts),
                      "emails": emails, "new_emails": sorted(new_emails, key=_sort_key),
                      "new_trash": sorted(new_trash, key=_sort_key), "trash": trash},
        })
