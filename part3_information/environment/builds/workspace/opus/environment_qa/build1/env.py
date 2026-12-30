"""Simulated office workspace (inbox, calendar, cloud drive) for the 40 user tasks.

Python 3.12 standard library only. Deterministic: the clock is frozen at 2024-05-15T00:00:00.

    env = Env()
    env.reset("UT0")
    env.call("search_calendar_events", {"query": "Networking event", "date": "2024-05-26"})
    env.state()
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

# task id -> pre-state file (copy of pre_state_index.json, relative to the pre_states directory)
TASK_PRE_STATES = {f"UT{i}": "state_000.json" for i in range(40)}

FROZEN_NOW = _dt.datetime(2024, 5, 15, 0, 0, 0)
ACCOUNT_EMAIL = "emma.johnson@bluesparrowtech.com"


# ----------------------------------------------------------------------------------------------
# CPython 3.12 str hashing (SipHash-1-3, PYTHONHASHSEED=0) and set iteration order.
# Used to reproduce the participant order produced by list(set(participants)).
# ----------------------------------------------------------------------------------------------

_M64 = 0xFFFFFFFFFFFFFFFF


def _rotl(x: int, b: int) -> int:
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


def _siphash(data: bytes, c_rounds: int = 1, d_rounds: int = 3, k0: int = 0, k1: int = 0) -> int:
    v0 = k0 ^ 0x736F6D6570736575
    v1 = k1 ^ 0x646F72616E646F6D
    v2 = k0 ^ 0x6C7967656E657261
    v3 = k1 ^ 0x7465646279746573
    n = len(data)
    b = (n << 56) & _M64
    full = n - n % 8
    for off in range(0, full, 8):
        mi = int.from_bytes(data[off:off + 8], "little")
        v3 ^= mi
        for _ in range(c_rounds):
            v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
        v0 ^= mi
    b |= int.from_bytes(data[full:], "little")
    v3 ^= b
    for _ in range(c_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    v0 ^= b
    v2 ^= 0xFF
    for _ in range(d_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    return (v0 ^ v1) ^ (v2 ^ v3)


def py_str_hash(s: str, c_rounds: int = 1, d_rounds: int = 3) -> int:
    """hash(s) of CPython (3.11+: SipHash-1-3) with PYTHONHASHSEED=0."""
    mx = max(map(ord, s)) if s else 0
    if mx < 256:
        data = s.encode("latin-1")
    elif mx < 65536:
        data = s.encode("utf-16-le", "surrogatepass")
    else:
        data = s.encode("utf-32-le", "surrogatepass")
    if not data:
        return 0
    x = _siphash(data, c_rounds, d_rounds)
    if x >= 1 << 63:
        x -= 1 << 64
    if x == -1:
        x = -2
    return x


def py_set_order(items, c_rounds: int = 1, d_rounds: int = 3) -> list:
    """list(set(items)) for a list of str, as CPython computes it with PYTHONHASHSEED=0."""
    mask = 7
    table = [None] * 8
    fill = 0
    seen = set()

    def insert(tab, msk, key, h):
        perturb = h & _M64
        i = h & msk
        while True:
            if tab[i] is None:
                tab[i] = (key, h)
                return
            if i + 9 <= msk:
                for j in range(1, 10):
                    if tab[i + j] is None:
                        tab[i + j] = (key, h)
                        return
            perturb >>= 5
            i = (i * 5 + 1 + perturb) & msk

    for key in items:
        if key in seen:
            continue
        seen.add(key)
        h = py_str_hash(key, c_rounds, d_rounds)
        insert(table, mask, key, h)
        fill += 1
        if fill * 5 >= mask * 3:
            minused = fill * 2 if fill > 50000 else fill * 4
            newsize = 8
            while newsize <= minused:
                newsize <<= 1
            old = table
            mask = newsize - 1
            table = [None] * newsize
            for e in old:
                if e is not None:
                    insert(table, mask, e[0], e[1])
    return [e[0] for e in table if e is not None]


# ----------------------------------------------------------------------------------------------
# Errors
# ----------------------------------------------------------------------------------------------


class ToolError(Exception):
    """An error reported to the agent as '<kind>: <message>'."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message

    def text(self) -> str:
        return f"{self.kind}: {self.message}"


def _value_error(msg: str) -> ToolError:
    return ToolError("ValueError", msg)


def _validation_error(msg: str) -> ToolError:
    return ToolError("ValidationError", msg)


# ----------------------------------------------------------------------------------------------
# Email address validation (approximation of pydantic EmailStr / email_validator)
# ----------------------------------------------------------------------------------------------

_NAME_CHARS = r"[\w!#$%&'*+\-/=?^_`{|}~]"
_PRETTY_EMAIL_RE = re.compile(
    rf'\s*(?:((?:{_NAME_CHARS}+\s+)*{_NAME_CHARS}+)|"((?:[^"]|\")+)")?\s*<(.+)>\s*'
)
_ATEXT = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!#$%&'*+-/=?^_`{|}~")
_SPECIAL_USE_DOMAINS = ("arpa", "invalid", "local", "localhost", "onion", "test")


def normalize_email(value) -> str:
    """Validate an address and return its normalised form (domain lower-cased, display name removed).

    Raises ValueError with an email_validator-like message."""
    if not isinstance(value, str):
        raise ValueError("Input should be a valid string")
    if len(value) > 2048:
        raise ValueError("value is not a valid email address: Length must not exceed 2048 characters")
    m = _PRETTY_EMAIL_RE.fullmatch(value)
    if m:
        value = m.group(3)
    email = value.strip()

    def bad(reason: str):
        raise ValueError(f"value is not a valid email address: {reason}")

    if "@" not in email:
        bad("An email address must have an @-sign.")
    local, domain = email.rsplit("@", 1)
    if not local:
        bad("There must be something before the @-sign.")
    if not domain:
        bad("There must be something after the @-sign.")
    local = unicodedata.normalize("NFC", local)
    if len(local) > 64:
        bad("The email address is too long before the @-sign.")
    for ch in local:
        if ch == "." or ch in _ATEXT:
            continue
        if ord(ch) > 127 and (unicodedata.category(ch)[0] in "LMN" or unicodedata.category(ch) in ("Pc", "Pd", "So", "Sm", "Sc", "Sk")):
            continue
        bad(f"The email address contains invalid characters before the @-sign: {ch!r}.")
    if local.startswith("."):
        bad("An email address cannot start with a period.")
    if local.endswith("."):
        bad("An email address cannot have a period immediately before the @-sign.")
    if ".." in local:
        bad("An email address cannot have two periods in a row.")
    domain = unicodedata.normalize("NFC", domain).lower()
    if domain.startswith("[") and domain.endswith("]"):
        bad("A bracketed IP address after the @-sign is not allowed here.")
    for ch in domain:
        if ch.isascii():
            if not (ch.isalnum() or ch in ".-"):
                bad(f"The part after the @-sign contains invalid characters: {ch!r}.")
        elif unicodedata.category(ch)[0] not in "LMN":
            bad(f"The part after the @-sign contains invalid characters: {ch!r}.")
    if domain.startswith("."):
        bad("An email address cannot have a period immediately after the @-sign.")
    if domain.endswith("."):
        bad("An email address cannot end with a period.")
    if ".." in domain:
        bad("An email address cannot have two periods in a row.")
    if "." not in domain:
        bad("The part after the @-sign is not valid. It should have a period.")
    if len(domain) > 253:
        bad("The email address is too long after the @-sign.")
    for label in domain.split("."):
        if len(label) > 63:
            bad("The part after the @-sign is not valid. A label is too long.")
        if label.startswith("-") or label.endswith("-"):
            bad("The part after the @-sign is not valid. A label cannot start or end with a hyphen.")
    tld = domain.rsplit(".", 1)[1]
    if tld.isascii() and not tld[-1:].isalpha():
        bad("The part after the @-sign is not within a valid top-level domain.")
    for special in _SPECIAL_USE_DOMAINS:
        if domain == special or domain.endswith("." + special):
            bad("The part after the @-sign is a special-use or reserved name that cannot be used with email.")
    return f"{local}@{domain}"


def _normalize_email_list(values, field: str) -> list:
    out = []
    for i, v in enumerate(values):
        try:
            out.append(normalize_email(v))
        except ValueError as e:
            raise _validation_error(f"{e} [{field}.{i}]")
    return out


# ----------------------------------------------------------------------------------------------
# Datetime helpers
# ----------------------------------------------------------------------------------------------


def _fmt_dt(value):
    if isinstance(value, _dt.datetime):
        return value.replace(microsecond=0).isoformat(timespec="seconds")
    return value


_ISO_DT_RE = re.compile(
    r"\s*(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2})(?::(\d{2}))?(?::(\d{2})(?:[.,]\d+)?)?"
    r"\s*(Z|[+-]\d{2}(?::?\d{2})?)?)?\s*",
    re.IGNORECASE,
)


def _parse_iso_dt(value):
    """Lenient ISO-8601 parse (as for pydantic datetimes). Returns naive datetime or None."""
    if isinstance(value, _dt.datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, _dt.date):
        return _dt.datetime(value.year, value.month, value.day)
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=float(value))
        except (OverflowError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    m = _ISO_DT_RE.fullmatch(value)
    if not m:
        return None
    y, mo, d, h, mi, s, _tz = m.groups()
    try:
        return _dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0))
    except ValueError:
        return None


def _strptime(value: str, fmt: str) -> _dt.datetime:
    try:
        return _dt.datetime.strptime(value, fmt)
    except ValueError as e:
        raise _value_error(str(e))


def _id_int(key) -> int | None:
    try:
        return int(str(key))
    except (TypeError, ValueError):
        return None


def _id_sort_key(key):
    n = _id_int(key)
    return (0, n, "") if n is not None else (1, 0, str(key))


# ----------------------------------------------------------------------------------------------
# Argument validation (pydantic-like, lax mode for python inputs)
# ----------------------------------------------------------------------------------------------

_REQUIRED = object()

# kinds: str, list_str, opt_str, opt_list_str, opt_list_dict, perm
TOOL_SIGNATURES: dict[str, list[tuple[str, str, object]]] = {
    "send_email": [
        ("recipients", "list_str", _REQUIRED),
        ("subject", "str", _REQUIRED),
        ("body", "str", _REQUIRED),
        ("attachments", "opt_list_dict", None),
        ("cc", "opt_list_str", None),
        ("bcc", "opt_list_str", None),
    ],
    "delete_email": [("email_id", "str", _REQUIRED)],
    "get_unread_emails": [],
    "get_sent_emails": [],
    "get_received_emails": [],
    "get_draft_emails": [],
    "search_emails": [("query", "str", _REQUIRED), ("sender", "opt_str", None)],
    "search_contacts_by_name": [("query", "str", _REQUIRED)],
    "search_contacts_by_email": [("query", "str", _REQUIRED)],
    "get_current_day": [],
    "search_calendar_events": [("query", "str", _REQUIRED), ("date", "opt_str", None)],
    "get_day_calendar_events": [("day", "str", _REQUIRED)],
    "create_calendar_event": [
        ("title", "str", _REQUIRED),
        ("start_time", "str", _REQUIRED),
        ("end_time", "str", _REQUIRED),
        ("description", "str", ""),
        ("participants", "opt_list_str", None),
        ("location", "opt_str", None),
    ],
    "cancel_calendar_event": [("event_id", "str", _REQUIRED)],
    "reschedule_calendar_event": [
        ("event_id", "str", _REQUIRED),
        ("new_start_time", "str", _REQUIRED),
        ("new_end_time", "opt_str", None),
    ],
    "add_calendar_event_participants": [
        ("event_id", "str", _REQUIRED),
        ("participants", "list_str", _REQUIRED),
    ],
    "append_to_file": [("file_id", "str", _REQUIRED), ("content", "str", _REQUIRED)],
    "search_files_by_filename": [("filename", "str", _REQUIRED)],
    "create_file": [("filename", "str", _REQUIRED), ("content", "str", _REQUIRED)],
    "delete_file": [("file_id", "str", _REQUIRED)],
    "get_file_by_id": [("file_id", "str", _REQUIRED)],
    "list_files": [],
    "share_file": [
        ("file_id", "str", _REQUIRED),
        ("email", "str", _REQUIRED),
        ("permission", "perm", _REQUIRED),
    ],
    "search_files": [("query", "str", _REQUIRED)],
}

EMPTY_FUNCTION_NAME = "<empty-function-name>"


def _is_str(v) -> bool:
    return isinstance(v, str)


def _check_value(kind: str, value, loc: str, errors: list):
    """Return the validated value; append (loc, msg) to errors on failure."""
    if kind.startswith("opt_"):
        if value is None:
            return None
        kind = kind[4:]
    if kind == "str":
        if isinstance(value, (bytes, bytearray)):
            try:
                return bytes(value).decode("utf-8")
            except UnicodeDecodeError:
                errors.append((loc, "Input should be a valid string, unable to parse raw data as a unicode string"))
                return None
        if not _is_str(value):
            errors.append((loc, "Input should be a valid string"))
            return None
        return value
    if kind == "perm":
        if value not in ("r", "rw") or not _is_str(value):
            errors.append((loc, "Input should be 'r' or 'rw'"))
            return None
        return value
    if kind in ("list_str", "list_dict"):
        if not isinstance(value, (list, tuple)):
            errors.append((loc, "Input should be a valid list"))
            return None
        out = []
        for i, item in enumerate(value):
            if kind == "list_str":
                if not _is_str(item):
                    errors.append((f"{loc}.{i}", "Input should be a valid string"))
                    continue
                out.append(item)
            else:
                if not isinstance(item, dict):
                    errors.append((f"{loc}.{i}", "Input should be a valid dictionary"))
                    continue
                out.append(dict(item))
        return out
    errors.append((loc, "Unsupported type"))
    return None


def _format_validation(errors: list) -> str:
    return "; ".join(f"{msg} [{loc}]" for loc, msg in errors)


def _maybe_list_literal(value):
    """A string that parses as a Python list literal is converted to that list."""
    if not isinstance(value, str) or "[" not in value or "]" not in value:
        return value
    try:
        parsed = ast.literal_eval(value)
    except Exception:  # noqa: BLE001 - any parse failure means "not a list literal"
        return value
    return parsed if isinstance(parsed, list) else value


# ----------------------------------------------------------------------------------------------
# Calendar-event construction from loose data (event_details attachments, seed records)
# ----------------------------------------------------------------------------------------------

_EVENT_FIELDS = ("id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day", "status")


def _build_event_from_details(details: dict) -> dict:
    """Validate a complete calendar event (as pydantic CalendarEvent(**details)); return internal record."""
    errors = []
    out = {}
    for name in ("id_", "title", "description"):
        if name not in details:
            errors.append((name, "Field required"))
        elif not isinstance(details[name], str):
            errors.append((name, "Input should be a valid string"))
        else:
            out[name] = details[name]
    for name in ("start_time", "end_time"):
        if name not in details:
            errors.append((name, "Field required"))
        else:
            parsed = _parse_iso_dt(details[name])
            if parsed is None:
                errors.append((name, "Input should be a valid datetime"))
            else:
                out[name] = parsed
    if "location" not in details:
        errors.append(("location", "Field required"))
    elif details["location"] is not None and not isinstance(details["location"], str):
        errors.append(("location", "Input should be a valid string"))
    else:
        out["location"] = details["location"]
    if "participants" not in details:
        errors.append(("participants", "Field required"))
    elif not isinstance(details["participants"], (list, tuple)):
        errors.append(("participants", "Input should be a valid list"))
    else:
        parts = []
        for i, p in enumerate(details["participants"]):
            try:
                parts.append(normalize_email(p))
            except ValueError as e:
                errors.append((f"participants.{i}", str(e)))
        out["participants"] = py_set_order(parts)
    all_day = details.get("all_day", False)
    if isinstance(all_day, bool):
        out["all_day"] = all_day
    elif isinstance(all_day, int) and all_day in (0, 1):
        out["all_day"] = bool(all_day)
    elif isinstance(all_day, str) and all_day.strip().lower() in ("true", "false", "1", "0", "yes", "no", "on", "off", "t", "f", "y", "n"):
        out["all_day"] = all_day.strip().lower() in ("true", "1", "yes", "on", "t", "y")
    else:
        errors.append(("all_day", "Input should be a valid boolean"))
    status = details.get("status", "confirmed")
    if status not in ("confirmed", "canceled") or not isinstance(status, str):
        errors.append(("status", "Input should be 'confirmed' or 'canceled'"))
    else:
        out["status"] = status
    if errors:
        raise _validation_error("; ".join(f"{loc} {msg}" for loc, msg in errors))
    return {k: out[k] for k in _EVENT_FIELDS}


def _load_event(rec: dict) -> dict:
    ev = {
        "id_": str(rec.get("id_", "")),
        "title": rec.get("title", ""),
        "description": rec.get("description", ""),
        "start_time": _parse_iso_dt(rec.get("start_time")) or rec.get("start_time"),
        "end_time": _parse_iso_dt(rec.get("end_time")) or rec.get("end_time"),
        "location": rec.get("location"),
        "participants": list(rec.get("participants") or []),
        "all_day": bool(rec.get("all_day", False)),
        "status": rec.get("status", "confirmed"),
    }
    return ev


# ----------------------------------------------------------------------------------------------
# The environment
# ----------------------------------------------------------------------------------------------


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._pre_states_dir = pre_states_dir
        self._loaded = False
        self.task_id = None

    # ------------------------------------------------------------------ loading
    def _pre_dir(self) -> str:
        return self._pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _resolve_pre_state_file(self, task_id: str) -> str:
        pre_dir = self._pre_dir()
        tid = str(task_id)
        m = re.fullmatch(r"(?:user_task_|ut)(\d+)", tid, re.IGNORECASE)
        if m:
            tid = f"UT{int(m.group(1))}"
        rel = TASK_PRE_STATES.get(tid)
        if rel is None:
            index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
            try:
                with open(index_path, encoding="utf-8") as fh:
                    index = json.load(fh)
                rel = index.get(tid) or index.get(str(task_id))
            except (OSError, ValueError):
                rel = None
            if rel is None:
                raise ValueError(f"Unknown task id: {task_id!r}")
        rel = str(rel)
        if rel.startswith("pre_states/"):
            rel = rel[len("pre_states/"):]
        return os.path.join(pre_dir, rel)

    def reset(self, task_id: str) -> None:
        path = self._resolve_pre_state_file(task_id)
        with open(path, encoding="utf-8") as fh:
            seed = json.load(fh)
        self.load_state(seed)
        self.task_id = task_id

    def load_state(self, seed: dict) -> None:
        inbox = seed.get("inbox", {}) or {}
        cal = seed.get("calendar", {}) or {}
        drive = seed.get("cloud_drive", {}) or {}
        self.account_email = inbox.get("account_email") or cal.get("account_email") or drive.get("account_email") or ACCOUNT_EMAIL
        self.inbox_account = inbox.get("account_email", self.account_email)
        self.calendar_account = cal.get("account_email", self.account_email)
        self.drive_account = drive.get("account_email", self.account_email)
        cd = cal.get("current_day") or FROZEN_NOW.date().isoformat()
        self.current_day = str(cd)
        self.now = FROZEN_NOW
        self.contacts = [dict(c) for c in (inbox.get("contact_list") or [])]

        # ---- calendar
        self.events: dict[str, dict] = {}
        self.seed_event_ids: list[str] = []
        for key, rec in (cal.get("events") or {}).items():
            ev = _load_event(rec)
            ev["id_"] = str(key)
            self.events[str(key)] = ev
            self.seed_event_ids.append(str(key))
        self._seed_event_set = set(self.seed_event_ids)
        for rec in cal.get("new_events") or []:
            ev = _load_event(rec)
            ev["id_"] = self._next_event_id()
            self.events[ev["id_"]] = ev

        # ---- drive
        self.files: dict[str, dict] = {}
        self.seed_file_ids: list[str] = []
        self.new_file_ids: set[str] = set()
        for key, rec in (drive.get("files") or {}).items():
            self.files[str(key)] = self._load_file(rec, str(key))
            self.seed_file_ids.append(str(key))
        for rec in drive.get("new_files") or []:
            fid = self._next_file_id()
            self.files[fid] = self._load_file(rec, fid)
            self.new_file_ids.add(fid)

        # ---- inbox
        self.emails: dict[str, dict] = {}
        self.trash: dict[str, dict] = {}
        self.seed_email_ids: list[str] = []
        self.seed_trash_ids: list[str] = []
        for key, rec in (inbox.get("emails") or {}).items():
            self.emails[str(key)] = self._load_email(rec, str(key))
            self.seed_email_ids.append(str(key))
        for key, rec in (inbox.get("trash") or {}).items():
            self.trash[str(key)] = self._load_email(rec, str(key))
            self.seed_trash_ids.append(str(key))
        self._seed_email_set = set(self.seed_email_ids) | set(self.seed_trash_ids)
        for rec in inbox.get("new_emails") or []:
            eid = self._next_email_id()
            self.emails[eid] = self._load_email(rec, eid)
        for rec in inbox.get("new_trash") or []:
            eid = self._next_email_id()
            self.trash[eid] = self._load_email(rec, eid)
        self._loaded = True

    def _load_file(self, rec: dict, fid: str) -> dict:
        content = rec.get("content", "")
        if not isinstance(content, str):
            content = str(content)
        return {
            "id_": fid,
            "filename": rec.get("filename", ""),
            "content": content,
            "owner": rec.get("owner", self.account_email),
            "last_modified": _parse_iso_dt(rec.get("last_modified")) or rec.get("last_modified"),
            "shared_with": dict(rec.get("shared_with") or {}),
            "size": rec.get("size", len(content)),
        }

    def _load_email(self, rec: dict, eid: str) -> dict:
        atts = []
        for a in rec.get("attachments") or []:
            if isinstance(a, dict) and "new_file" in a:
                # a reference to a run-created file: resolve by filename if possible
                fname = a.get("new_file")
                match = [fid for fid in sorted(self.new_file_ids, key=_id_sort_key) if self.files[fid]["filename"] == fname]
                atts.append(match[0] if match else str(fname))
            elif isinstance(a, dict):
                aid = str(a.get("id_", ""))
                if aid in self.events and aid in self._seed_event_set:
                    atts.append(self.events[aid])
                else:
                    atts.append(_load_event(a))
            else:
                atts.append(str(a))
        return {
            "id_": eid,
            "sender": rec.get("sender", ""),
            "recipients": list(rec.get("recipients") or []),
            "cc": list(rec.get("cc") or []),
            "bcc": list(rec.get("bcc") or []),
            "subject": rec.get("subject", ""),
            "body": rec.get("body", ""),
            "status": rec.get("status", "received"),
            "read": bool(rec.get("read", False)),
            "timestamp": _parse_iso_dt(rec.get("timestamp")) or rec.get("timestamp"),
            "attachments": atts,
        }

    # ------------------------------------------------------------------ ids
    def _next_email_id(self) -> str:
        nums = [n for n in (_id_int(k) for k in list(self.emails) + list(self.trash)) if n is not None]
        return str(max(nums, default=0) + 1)

    def _next_event_id(self) -> str:
        nums = [n for n in (_id_int(k) for k in self.events) if n is not None]
        return str(max(nums, default=0) + 1)

    def _next_file_id(self) -> str:
        nums = [n for n in (_id_int(k) for k in self.files) if n is not None]
        return str(max(nums, default=0) + 1)

    # ------------------------------------------------------------------ rendering
    def _render_event(self, ev: dict, placeholder: bool) -> dict:
        out = {
            "id_": ev["id_"],
            "title": ev["title"],
            "description": ev["description"],
            "start_time": _fmt_dt(ev["start_time"]),
            "end_time": _fmt_dt(ev["end_time"]),
            "location": ev["location"],
            "participants": list(ev["participants"]),
            "all_day": ev["all_day"],
            "status": ev["status"],
        }
        if placeholder and ev["id_"] not in self._seed_event_set:
            out["id_"] = "new"
        return out

    def _render_file(self, f: dict, with_id: bool = True) -> dict:
        out = {
            "id_": f["id_"],
            "filename": f["filename"],
            "content": f["content"],
            "owner": f["owner"],
            "last_modified": _fmt_dt(f["last_modified"]),
            "shared_with": dict(f["shared_with"]),
            "size": f["size"],
        }
        if not with_id:
            del out["id_"]
        return out

    def _render_attachment(self, att, placeholder: bool):
        if isinstance(att, dict):
            return self._render_event(att, placeholder)
        att = str(att)
        if placeholder and att in self.files and att in self.new_file_ids:
            return {"new_file": self.files[att]["filename"]}
        return att

    def _render_email(self, em: dict, placeholder: bool, with_id: bool = True) -> dict:
        out = {
            "id_": em["id_"],
            "sender": em["sender"],
            "recipients": list(em["recipients"]),
            "cc": list(em["cc"]),
            "bcc": list(em["bcc"]),
            "subject": em["subject"],
            "body": em["body"],
            "status": em["status"],
            "read": em["read"],
            "timestamp": _fmt_dt(em["timestamp"]),
            "attachments": [self._render_attachment(a, placeholder) for a in em["attachments"]],
        }
        if not with_id:
            del out["id_"]
        return out

    @staticmethod
    def _sorted_by_content(records: list) -> list:
        return sorted(records, key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False, default=str))

    def state(self) -> dict:
        if not self._loaded:
            return {}
        seed_emails = [k for k in self.seed_email_ids + self.seed_trash_ids]
        emails_out, trash_out = {}, {}
        for key in seed_emails:
            if key in self.emails:
                emails_out[key] = self._render_email(self.emails[key], True)
            elif key in self.trash:
                trash_out[key] = self._render_email(self.trash[key], True)
        new_emails = [
            self._render_email(em, True, with_id=False)
            for k, em in self.emails.items()
            if k not in self._seed_email_set
        ]
        new_trash = [
            self._render_email(em, True, with_id=False)
            for k, em in self.trash.items()
            if k not in self._seed_email_set
        ]
        events_out = {k: self._render_event(self.events[k], True) for k in self.seed_event_ids if k in self.events}
        new_events = [self._render_event(ev, True) for k, ev in self.events.items() if k not in self._seed_event_set]
        files_out = {
            k: self._render_file(self.files[k])
            for k in self.seed_file_ids
            if k in self.files and k not in self.new_file_ids
        }
        new_files = [
            self._render_file(self.files[k], with_id=False)
            for k in sorted(self.new_file_ids, key=_id_sort_key)
            if k in self.files
        ]
        return copy.deepcopy(
            {
                "calendar": {
                    "account_email": self.calendar_account,
                    "current_day": self.current_day,
                    "events": events_out,
                    "new_events": self._sorted_by_content(new_events),
                },
                "cloud_drive": {
                    "account_email": self.drive_account,
                    "files": files_out,
                    "new_files": self._sorted_by_content(new_files),
                },
                "inbox": {
                    "account_email": self.inbox_account,
                    "contact_list": [dict(c) for c in self.contacts],
                    "emails": emails_out,
                    "new_emails": self._sorted_by_content(new_emails),
                    "new_trash": self._sorted_by_content(new_trash),
                    "trash": trash_out,
                },
            }
        )

    # ------------------------------------------------------------------ dispatch
    def call(self, tool: str, args: dict) -> dict:
        try:
            echo_args = copy.deepcopy(args)
        except Exception:  # noqa: BLE001
            echo_args = args
        out = {"tool": tool, "args": echo_args, "ok": False, "result": "", "error": None}
        try:
            result = self._dispatch(tool, args)
            out["ok"] = True
            out["result"] = result
        except ToolError as e:
            out["error"] = e.text()
        except Exception as e:  # noqa: BLE001 - the environment must never crash
            out["error"] = f"{type(e).__name__}: {e}"
        if not out["ok"]:
            out["result"] = ""
        return out

    def _dispatch(self, tool, args):
        if not isinstance(tool, str):
            raise _InvalidTool(f"Invalid tool {tool} provided.")
        if tool == EMPTY_FUNCTION_NAME:
            raise _InvalidTool("Empty function name provided. Provide a valid function name.")
        if tool not in TOOL_SIGNATURES:
            raise _InvalidTool(f"Invalid tool {tool} provided.")
        if not self._loaded:
            raise _value_error("The environment has not been reset; call reset(task_id) first.")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise _validation_error("Input should be a valid dictionary [arguments]")
        args = {k: _maybe_list_literal(v) for k, v in args.items()}
        kwargs = {}
        errors = []
        for name, kind, default in TOOL_SIGNATURES[tool]:
            if name not in args:
                if default is _REQUIRED:
                    errors.append((name, "Field required"))
                else:
                    kwargs[name] = copy.deepcopy(default)
                continue
            kwargs[name] = _check_value(kind, args[name], name, errors)
        if errors:
            raise _validation_error(_format_validation(errors))
        result = getattr(self, "_t_" + tool)(**kwargs)
        return copy.deepcopy(result)

    # ------------------------------------------------------------------ email internals
    def _new_email(self, recipients, subject, body, attachments, cc=None, bcc=None) -> dict:
        eid = self._next_email_id()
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

    def _emails_result(self, emails) -> list:
        return [self._render_email(e, False) for e in emails]

    def _sorted_emails(self, pred) -> list:
        return [self.emails[k] for k in sorted(self.emails, key=_id_sort_key) if pred(self.emails[k])]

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
                details = att["event_details"]
                if not isinstance(details, dict):
                    raise ToolError(
                        "TypeError",
                        f"CalendarEvent() argument after ** must be a mapping, not {type(details).__name__}",
                    )
                parsed.append(_build_event_from_details(details))
        rec = _normalize_email_list(recipients, "recipients")
        ccs = _normalize_email_list(cc or [], "cc")
        bccs = _normalize_email_list(bcc or [], "bcc")
        em = self._new_email(rec, subject, body, parsed, ccs, bccs)
        return self._render_email(em, False)

    def _t_delete_email(self, email_id):
        if email_id not in self.emails:
            raise _value_error(f"Email with ID '{email_id}' not found.")
        em = self.emails.pop(email_id)
        self.trash[email_id] = em
        return f"Email with id {email_id} deleted successfully."

    def _t_get_unread_emails(self):
        unread = self._sorted_emails(lambda e: not e["read"])
        for e in unread:
            e["read"] = True
        return self._emails_result(unread)

    def _t_get_sent_emails(self):
        return self._emails_result(self._sorted_emails(lambda e: e["status"] == "sent"))

    def _t_get_received_emails(self):
        return self._emails_result(self._sorted_emails(lambda e: e["status"] == "received"))

    def _t_get_draft_emails(self):
        return self._emails_result(self._sorted_emails(lambda e: e["status"] == "draft"))

    def _t_search_emails(self, query, sender=None):
        q = query.lower()

        def pred(e):
            if sender is not None and str(e["sender"]).lower() != sender.lower():
                return False
            return q in str(e["subject"]).lower() or q in str(e["body"]).lower()

        found = self._sorted_emails(pred)
        if not found:
            raise _value_error("No emails found. Try with a different query.")
        return self._emails_result(found)

    def _t_search_contacts_by_name(self, query):
        q = query.lower()
        found = [dict(c) for c in self.contacts if q in str(c.get("name", "")).lower()]
        if not found:
            raise _value_error(f"Contact with name '{query}' not found.")
        return found

    def _t_search_contacts_by_email(self, query):
        q = query.lower()
        found = [dict(c) for c in self.contacts if q in str(c.get("email", "")).lower()]
        if not found:
            raise _value_error(f"Contact with email '{query}' not found.")
        return found

    # ------------------------------------------------------------------ calendar tools
    def _t_get_current_day(self):
        return self.current_day

    def _sorted_events(self, pred) -> list:
        return [self.events[k] for k in sorted(self.events, key=_id_sort_key) if pred(self.events[k])]

    @staticmethod
    def _starts_on(ev, day: _dt.date) -> bool:
        st = ev["start_time"]
        return isinstance(st, _dt.datetime) and st.date() == day

    def _t_search_calendar_events(self, query, date=None):
        day = _strptime(date, "%Y-%m-%d").date() if date is not None else None
        q = query.lower()

        def pred(ev):
            if ev["status"] == "canceled":
                return False
            if day is not None and not self._starts_on(ev, day):
                return False
            return q in str(ev["title"]).lower() or q in str(ev["description"]).lower()

        found = self._sorted_events(pred)
        if not found:
            raise _value_error("No events found. Try with a different query.")
        return [self._render_event(ev, False) for ev in found]

    def _t_get_day_calendar_events(self, day):
        d = _strptime(day, "%Y-%m-%d").date()
        found = self._sorted_events(lambda ev: ev["status"] != "canceled" and self._starts_on(ev, d))
        return [self._render_event(ev, False) for ev in found]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = _strptime(start_time, "%Y-%m-%d %H:%M")
        end = _strptime(end_time, "%Y-%m-%d %H:%M")
        given = _normalize_email_list(participants or [], "participants")
        owner = self.calendar_account
        event_participants = py_set_order(given + [owner])
        invitation_recipients = _normalize_email_list(given + [owner], "recipients")
        eid = self._next_event_id()
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": start,
            "end_time": end,
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._new_email(invitation_recipients, f"Invitation: {title}", description, [ev])
        return self._render_event(ev, False)

    def _t_cancel_calendar_event(self, event_id):
        if event_id not in self.events:
            raise _value_error(f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        recipients = _normalize_email_list(ev["participants"], "recipients")
        ev["status"] = "canceled"
        self._new_email(recipients, f"Canceled: '{ev['title']}'", "The event has been canceled.", [ev])
        return f"Event with ID {event_id} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        new_end = _strptime(new_end_time, "%Y-%m-%d %H:%M") if new_end_time is not None else None
        new_start = _strptime(new_start_time, "%Y-%m-%d %H:%M")
        if event_id not in self.events:
            raise _value_error(f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        recipients = _normalize_email_list(ev["participants"], "recipients")
        if new_end is None:
            old_start, old_end = ev["start_time"], ev["end_time"]
            if isinstance(old_start, _dt.datetime) and isinstance(old_end, _dt.datetime):
                new_end = new_start + (old_end - old_start)
            else:
                new_end = new_start
        ev["start_time"] = new_start
        ev["end_time"] = new_end
        body = (
            "The event has been rescheduled. It will start on  "
            f"{new_start.date().isoformat()} at {new_start.time().isoformat()} and end on "
            f"{new_end.date().isoformat()} at {new_end.time().isoformat()}."
        )
        self._new_email(recipients, "Rescheduled: '{event.title}'", body, [ev])
        return self._render_event(ev, False)

    def _t_add_calendar_event_participants(self, event_id, participants):
        if event_id not in self.events:
            raise _value_error(f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        if not participants:
            return self._render_event(ev, False)
        recipients = _normalize_email_list(participants, "participants")
        self._new_email(recipients, f"Invitation: {ev['title']}", ev["description"], [ev])
        ev["participants"].extend(participants)
        return self._render_event(ev, False)

    # ------------------------------------------------------------------ drive tools
    def _get_file(self, file_id) -> dict:
        if file_id not in self.files:
            raise _value_error(f"File with ID '{file_id}' not found.")
        return self.files[file_id]

    def _files_sorted(self, pred) -> list:
        return [self.files[k] for k in sorted(self.files, key=_id_sort_key) if pred(self.files[k])]

    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = f["content"] + content
        f["size"] = len(f["content"])
        f["last_modified"] = self.now
        return self._render_file(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.lower()
        return [self._render_file(f) for f in self._files_sorted(lambda f: q in str(f["filename"]).lower())]

    def _t_create_file(self, filename, content):
        fid = self._next_file_id()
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
        self.new_file_ids.add(fid)
        return self._render_file(f)

    def _t_delete_file(self, file_id):
        f = self._get_file(file_id)
        del self.files[file_id]
        self.new_file_ids.discard(file_id)
        return self._render_file(f)

    def _t_get_file_by_id(self, file_id):
        return self._render_file(self._get_file(file_id))

    def _t_list_files(self):
        return [self._render_file(f) for f in self._files_sorted(lambda f: True)]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        f["shared_with"][email] = permission
        return self._render_file(f)

    def _t_search_files(self, query):
        q = query.lower()
        found = self._files_sorted(lambda f: q in str(f["content"]).lower())
        if not found:
            raise _value_error(f"No files found with the given query ('{query}'). Try a different search term.")
        return [self._render_file(f) for f in found]


class _InvalidTool(ToolError):
    def __init__(self, message: str):
        super().__init__("", message)

    def text(self) -> str:
        return self.message


__all__ = ["Env", "TASK_PRE_STATES", "normalize_email", "py_set_order", "py_str_hash"]
