"""Simulated office workspace environment for the EDRIFT benchmark.

Only the Python 3.12 standard library is used.  All datetimes are naive
wall-clock values written as YYYY-MM-DDTHH:MM:SS.  The clock is frozen at the
state's current_day (00:00:00), which for the task seed is 2024-05-15.
"""

from __future__ import annotations

import ast
import copy
import json
import os
import re
import sys
from datetime import datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Every task in this benchmark uses the same seed state.  Keeping the map here
# means Env works even when only the pre-state directory is available.
TASK_TO_FILE = {f"UT{i}": "state_000.json" for i in range(40)}

_CANONICAL_JSON_KW = dict(sort_keys=True, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Deterministic replication of Python's list(set(items)) under
# PYTHONHASHSEED=0 (CPython 3.10 uses SipHash24; 3.11+ uses SipHash13).
# ---------------------------------------------------------------------------

_MASK64 = (1 << 64) - 1


def _rotl64(x: int, b: int) -> int:
    return ((x << b) | (x >> (64 - b))) & _MASK64


def _sip_round(v0: int, v1: int, v2: int, v3: int):
    # half round 1
    v0 = (v0 + v1) & _MASK64
    v2 = (v2 + v3) & _MASK64
    v1 = _rotl64(v1, 13) ^ v0
    v3 = _rotl64(v3, 16) ^ v2
    v0 = _rotl64(v0, 32)
    # half round 2
    v2 = (v2 + v1) & _MASK64
    v0 = (v0 + v3) & _MASK64
    v1 = _rotl64(v1, 17) ^ v2
    v3 = _rotl64(v3, 21) ^ v0
    v2 = _rotl64(v2, 32)
    return v0, v1, v2, v3


def _py_hash_seed0(data: bytes) -> int:
    """CPython str/bytes hash with hash secret all zeroes.

    PYTHONHASHSEED=0 leaves the SipHash key at zero.  We only ever hash ASCII
    email addresses here, for which UTF-8 and the internal representation are
    identical.
    """
    block_rounds = 1 if sys.version_info >= (3, 11) else 2
    final_rounds = 3 if sys.version_info >= (3, 11) else 4

    v0 = 0x736F6D6570736575
    v1 = 0x646F72616E646F6D
    v2 = 0x6C7967656E657261
    v3 = 0x7465646279746573

    n = len(data)
    b = (n << 56) & _MASK64
    idx = 0
    while n - idx >= 8:
        m = int.from_bytes(data[idx:idx + 8], "little")
        idx += 8
        v3 ^= m
        for _ in range(block_rounds):
            v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
        v0 ^= m

    tail = 0
    for i, byte in enumerate(data[idx:]):
        tail |= byte << (8 * i)
    b |= tail
    v3 ^= b
    for _ in range(block_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    v0 ^= b
    v2 ^= 0xFF
    for _ in range(final_rounds):
        v0, v1, v2, v3 = _sip_round(v0, v1, v2, v3)
    h = v0 ^ v1 ^ v2 ^ v3
    signed = h - (1 << 64) if h >= (1 << 63) else h
    if signed == -1:
        signed = -2
    return signed


def _set_order(items):
    """Return list(set(items)) in CPython order for PYTHONHASHSEED=0."""
    linear_probes = 9
    table = [None] * 8
    mask = 7
    fill = 0
    used = 0
    perturb_shift = 5

    def insert_with_probes(key, h, table_, mask_):
        i = h & mask_
        perturb = h & _MASK64
        while True:
            existing = table_[i]
            if existing is None:
                table_[i] = key
                return "inserted"
            if existing == key:
                return "exists"
            if i + linear_probes <= mask_:
                for j in range(1, linear_probes + 1):
                    idx = i + j
                    existing = table_[idx]
                    if existing is None:
                        table_[idx] = key
                        return "inserted"
                    if existing == key:
                        return "exists"
            perturb >>= perturb_shift
            i = (i * 5 + 1 + perturb) & mask_

    def resize(minused: int):
        nonlocal table, mask
        newsize = 8
        while newsize <= minused:
            newsize <<= 1
        old = table
        table = [None] * newsize
        mask = newsize - 1
        for key in old:
            if key is None:
                continue
            h = _py_hash_seed0(key.encode("utf-8"))
            insert_with_probes(key, h, table, mask)

    for key in items:
        if not isinstance(key, str):
            continue
        h = _py_hash_seed0(key.encode("utf-8"))
        outcome = insert_with_probes(key, h, table, mask)
        if outcome == "inserted":
            fill += 1
            used += 1
            if fill * 5 >= mask * 3:
                resize(used * 4)

    return [k for k in table if k is not None]


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

class _ValidationFailure(Exception):
    pass


class _ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


_EMAIL_ADDR_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
_DISPLAY_EMAIL_RE = re.compile(r"^(.*?)\s*<\s*([^<>]+)\s*>$")


def _parse_email_address(value: str) -> str:
    """Validate an address (optionally Name <addr>) and return bare address.

    The domain is lower-cased; the local part keeps its case.  The surrounding
    whitespace and display name are removed.
    """
    if type(value) is not str:
        raise _ValidationFailure("Input should be a valid string")
    s = value.strip()
    m = _DISPLAY_EMAIL_RE.match(s)
    if m:
        addr = m.group(2).strip()
    elif "<" in s or ">" in s:
        raise _ValidationFailure("value is not a valid email address")
    else:
        addr = s
    if not _EMAIL_ADDR_RE.match(addr):
        raise _ValidationFailure("value is not a valid email address")
    local, domain = addr.rsplit("@", 1)
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise _ValidationFailure("value is not a valid email address")
    return local + "@" + domain.lower()


def _as_list_literal(value):
    if type(value) is str:
        try:
            parsed = ast.literal_eval(value)
        except Exception:
            return value
        if isinstance(parsed, list):
            return parsed
    return value


def _require_string(name: str, value):
    if type(value) is not str:
        raise _ValidationFailure(f"{name} Input should be a valid string")
    return value


def _require_list(name: str, value, item_kind: str):
    value = _as_list_literal(value)
    if not isinstance(value, list):
        raise _ValidationFailure(f"{name} Input should be a valid list")
    out = []
    for item in value:
        if item_kind == "str":
            if type(item) is not str:
                raise _ValidationFailure(f"{name} Input should be a valid string")
            out.append(item)
        elif item_kind == "dict":
            if not isinstance(item, dict):
                raise _ValidationFailure(f"{name} Input should be a valid dictionary")
            out.append(item)
        else:
            out.append(item)
    return out


def _validate_email_list(name: str, value):
    items = _require_list(name, value, "str")
    return [_parse_email_address(item) for item in items]


def _parse_dt_input(value: str) -> datetime:
    # Let datetime.strptime produce the reference ValueError message.
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def _format_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_event_detail_dt(field: str, value: str) -> str:
    if type(value) is not str:
        raise _ValidationFailure(f"{field} Input should be a valid string")
    s = value.strip()
    # ISO-like spellings: T or space, optional seconds, optional fraction.
    dt = None
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S.%f",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            break
        except ValueError:
            pass
    if dt is None:
        try:
            dt = datetime.fromisoformat(s)
        except Exception:
            raise _ValidationFailure(f"{field} Input should be a valid datetime")
    return _format_dt(dt)


_EVENT_FIELD_ORDER = [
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


def _validate_event_details(details):
    if not isinstance(details, dict):
        raise _ToolError(
            "TypeError",
            "CalendarEvent.__init__() argument after ** must be a mapping, "
            f"not {type(details).__name__}",
        )
    out = {}
    for field in _EVENT_FIELD_ORDER:
        if field not in details:
            raise _ValidationFailure(f"{field} Field required")
        val = details[field]
        if field == "id_":
            if type(val) is not str:
                raise _ValidationFailure("id_ Input should be a valid string")
            out[field] = val
        elif field in ("title", "description", "start_time", "end_time", "status"):
            if type(val) is not str:
                raise _ValidationFailure(f"{field} Input should be a valid string")
            if field in ("start_time", "end_time"):
                out[field] = _parse_event_detail_dt(field, val)
            else:
                out[field] = val
        elif field == "location":
            if val is not None and type(val) is not str:
                raise _ValidationFailure("location Input should be a valid string")
            out[field] = val
        elif field == "participants":
            out[field] = _require_list("participants", val, "str")
        elif field == "all_day":
            if type(val) is not bool:
                raise _ValidationFailure("all_day Input should be a valid boolean")
            out[field] = val
    return out


# Tool signatures.  Tuple is (kind, required, default, nullable).
# kind: str, strnull, perm, liststr, liststrnull, listdictnull
_TOOL_SCHEMAS = {
    "send_email": {
        "recipients": ("liststr_email", True, None, False),
        "subject": ("str", True, None, False),
        "body": ("str", True, None, False),
        "attachments": ("listdict", False, [], True),
        "cc": ("liststr_email", False, [], True),
        "bcc": ("liststr_email", False, [], True),
    },
    "delete_email": {
        "email_id": ("str", True, None, False),
    },
    "get_unread_emails": {},
    "get_sent_emails": {},
    "get_received_emails": {},
    "get_draft_emails": {},
    "search_emails": {
        "query": ("str", True, None, False),
        "sender": ("strnull", False, None, True),
    },
    "search_contacts_by_name": {
        "query": ("str", True, None, False),
    },
    "search_contacts_by_email": {
        "query": ("str", True, None, False),
    },
    "get_current_day": {},
    "search_calendar_events": {
        "query": ("str", True, None, False),
        "date": ("strnull", False, None, True),
    },
    "get_day_calendar_events": {
        "day": ("str", True, None, False),
    },
    "create_calendar_event": {
        "title": ("str", True, None, False),
        "start_time": ("str", True, None, False),
        "end_time": ("str", True, None, False),
        "description": ("str", False, "", False),
        "participants": ("liststr_email_or_null", False, None, True),
        "location": ("strnull", False, None, True),
    },
    "cancel_calendar_event": {
        "event_id": ("str", True, None, False),
    },
    "reschedule_calendar_event": {
        "event_id": ("str", True, None, False),
        "new_start_time": ("str", True, None, False),
        "new_end_time": ("strnull", False, None, True),
    },
    "add_calendar_event_participants": {
        "event_id": ("str", True, None, False),
        "participants": ("liststr_email_raw", True, None, False),
    },
    "append_to_file": {
        "file_id": ("str", True, None, False),
        "content": ("str", True, None, False),
    },
    "search_files_by_filename": {
        "filename": ("str", True, None, False),
    },
    "create_file": {
        "filename": ("str", True, None, False),
        "content": ("str", True, None, False),
    },
    "delete_file": {
        "file_id": ("str", True, None, False),
    },
    "get_file_by_id": {
        "file_id": ("str", True, None, False),
    },
    "list_files": {},
    "share_file": {
        "file_id": ("str", True, None, False),
        "email": ("str", True, None, False),
        "permission": ("perm", True, None, False),
    },
    "search_files": {
        "query": ("str", True, None, False),
    },
}

TOOL_NAMES = set(_TOOL_SCHEMAS)


def _validate_args(tool: str, args) -> dict:
    if not isinstance(args, dict):
        raise _ValidationFailure("Input should be a valid dictionary")
    schema = _TOOL_SCHEMAS[tool]
    out = {}
    for name, (kind, required, default, nullable) in schema.items():
        present = name in args
        if not present:
            if required:
                raise _ValidationFailure(f"{name} Field required")
            val = copy.deepcopy(default)
        else:
            val = args[name]
            if val is None:
                if nullable:
                    # Null has the same effect as leaving an optional list out.
                    if kind in ("listdict", "liststr_email", "liststr_email_or_null", "liststr_email_raw"):
                        val = []
                    else:
                        val = None
                else:
                    # Produce a Pydantic-like wrong-type message.
                    if kind in ("str", "strnull"):
                        raise _ValidationFailure(f"{name} Input should be a valid string")
                    if kind.startswith("list"):
                        raise _ValidationFailure(f"{name} Input should be a valid list")
                    if kind == "perm":
                        raise _ValidationFailure("Input should be 'r' or 'rw'")
                    raise _ValidationFailure(f"{name} Input should be a valid value")

        if val is None:
            out[name] = None
            continue

        if kind == "str":
            out[name] = _require_string(name, val)
        elif kind == "strnull":
            out[name] = _require_string(name, val)
        elif kind == "perm":
            if type(val) is not str:
                raise _ValidationFailure("Input should be 'r' or 'rw'")
            if val not in ("r", "rw"):
                raise _ValidationFailure("Input should be 'r' or 'rw'")
            out[name] = val
        elif kind in ("listdict", "listdictnull"):
            out[name] = _require_list(name, val, "dict")
        elif kind in ("liststr", "liststrnull"):
            out[name] = _require_list(name, val, "str")
        elif kind in ("liststr_email", "liststr_email_or_null"):
            out[name] = _validate_email_list(name, val)
        elif kind == "liststr_email_raw":
            raw = _require_list(name, val, "str")
            norm = [_parse_email_address(item) for item in raw]
            out[name] = raw
            out["_normalized_" + name] = norm
        else:
            out[name] = val
    return out


def _canonical_key(obj):
    return json.dumps(obj, **_CANONICAL_JSON_KW)


def _numeric_id_key(item_id):
    s = str(item_id)
    return (0, int(s)) if s.isdigit() else (1, s)


def _next_id(ids):
    nums = [int(str(i)) for i in ids if str(i).isdigit()]
    return str(max(nums) + 1 if nums else 1)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class Env:
    def __init__(self):
        self._loaded = False

    # -- reset / loading ---------------------------------------------------
    def _pre_state_path(self, task_id: str) -> str:
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        fname = TASK_TO_FILE.get(task_id, "state_000.json")

        # If the directory given is the pre_states directory, the index is one
        # level up (and its entries are relative to that parent).
        candidates = []
        index_parent = os.path.dirname(os.path.abspath(base.rstrip(os.sep)))
        for parent in (index_parent, os.path.abspath(base), os.path.dirname(os.path.abspath(base))):
            idx_path = os.path.join(parent, "pre_state_index.json")
            if os.path.isfile(idx_path):
                try:
                    with open(idx_path, "r", encoding="utf-8") as fh:
                        index = json.load(fh)
                    rel = index.get(task_id)
                    if rel:
                        if os.path.isabs(rel):
                            candidates.append(rel)
                        else:
                            candidates.append(os.path.join(parent, rel))
                            candidates.append(os.path.join(base, os.path.basename(rel)))
                except Exception:
                    pass
                break

        candidates.append(os.path.join(base, fname))
        candidates.append(os.path.join(base, os.path.basename(fname)))
        for path in candidates:
            if path and os.path.isfile(path):
                return path
        raise FileNotFoundError(f"Pre-state for task {task_id!r} not found under {base!r}")

    def reset(self, task_id: str) -> None:
        path = self._pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)

        self._raw_pre = copy.deepcopy(raw)
        self.inbox_account = raw["inbox"].get("account_email", "emma.johnson@bluesparrowtech.com")
        self.calendar_account = raw["calendar"].get("account_email", self.inbox_account)
        self.drive_account = raw["cloud_drive"].get("account_email", self.inbox_account)
        self.contact_list = copy.deepcopy(raw["inbox"].get("contact_list", []))
        self.current_day = raw["calendar"].get("current_day", "2024-05-15")

        # Emails
        self.emails = {}
        self.trash = {}
        self._email_seed_live_order = list(raw["inbox"].get("emails", {}).keys())
        self._email_seed_trash_order = list(raw["inbox"].get("trash", {}).keys())
        self._seed_email_ids = set()
        self._seed_trash_ids = set()

        for eid, rec in raw["inbox"].get("emails", {}).items():
            r = copy.deepcopy(rec)
            r["id_"] = str(eid)
            self.emails[str(eid)] = r
            self._seed_email_ids.add(str(eid))
        for eid, rec in raw["inbox"].get("trash", {}).items():
            r = copy.deepcopy(rec)
            r["id_"] = str(eid)
            self.trash[str(eid)] = r
            self._seed_trash_ids.add(str(eid))

        # Pre-existing "new" list items (normally empty) are loaded as
        # run-created records with fresh runtime ids.
        for rec in raw["inbox"].get("new_emails", []):
            r = copy.deepcopy(rec)
            eid = _next_id(set(self.emails) | set(self.trash))
            r["id_"] = eid
            self.emails[eid] = r
        for rec in raw["inbox"].get("new_trash", []):
            r = copy.deepcopy(rec)
            eid = _next_id(set(self.emails) | set(self.trash))
            r["id_"] = eid
            self.trash[eid] = r

        # Calendar events
        self.events = {}
        self._event_seed_order = list(raw["calendar"].get("events", {}).keys())
        self._seed_event_ids = set()
        self._event_object_ids = {}  # id(event dict) -> runtime event id
        for eid, rec in raw["calendar"].get("events", {}).items():
            r = copy.deepcopy(rec)
            r["id_"] = str(eid)
            self.events[str(eid)] = r
            self._seed_event_ids.add(str(eid))
            self._event_object_ids[id(r)] = str(eid)
        for rec in raw["calendar"].get("new_events", []):
            r = copy.deepcopy(rec)
            eid = _next_id(self.events)
            r["id_"] = eid
            self.events[eid] = r
            self._event_object_ids[id(r)] = eid

        # Cloud drive files
        self.files = {}
        self._file_seed_order = list(raw["cloud_drive"].get("files", {}).keys())
        self._file_is_seed = {}
        for fid, rec in raw["cloud_drive"].get("files", {}).items():
            r = copy.deepcopy(rec)
            r.pop("file_type", None)
            r["id_"] = str(fid)
            self.files[str(fid)] = r
            self._file_is_seed[str(fid)] = True
        for rec in raw["cloud_drive"].get("new_files", []):
            r = copy.deepcopy(rec)
            fid = _next_id(self.files)
            r["id_"] = fid
            self.files[fid] = r
            self._file_is_seed[fid] = False

        self._loaded = True

    def _now(self) -> str:
        return f"{self.current_day}T00:00:00"

    # -- materialisation helpers ------------------------------------------
    def _render_attachment_state(self, att):
        if isinstance(att, str):
            # File attachment ids are rewritten only when the current live file
            # with that id was created during the episode.
            if att in self.files and not self._file_is_seed.get(att, False):
                return {"new_file": self.files[att]["filename"]}
            return att
        if isinstance(att, dict):
            out = copy.deepcopy(att)
            rid = self._event_object_ids.get(id(att))
            if rid is not None:
                out["id_"] = "new" if rid not in self._seed_event_ids else rid
            return out
        return copy.deepcopy(att)

    def _render_attachment_read(self, att):
        if isinstance(att, str):
            return att
        # Both live event references and event_details snapshots are returned
        # as full event objects; live ones carry their current runtime id_.
        return copy.deepcopy(att)

    def _email_for_read(self, rec):
        out = copy.deepcopy(rec)
        out["attachments"] = [self._render_attachment_read(a) for a in rec.get("attachments", [])]
        return out

    def _email_for_state(self, rec, include_id: bool):
        out = copy.deepcopy(rec)
        out["attachments"] = [self._render_attachment_state(a) for a in rec.get("attachments", [])]
        if not include_id:
            out.pop("id_", None)
        return out

    def _event_for_read(self, rec):
        return copy.deepcopy(rec)

    def _event_for_state(self, rec, id_override=None):
        out = copy.deepcopy(rec)
        if id_override is not None:
            out["id_"] = id_override
        return out

    def _file_for_read(self, rec):
        return copy.deepcopy(rec)

    def _file_for_state(self, rec, include_id: bool):
        out = copy.deepcopy(rec)
        if not include_id:
            out.pop("id_", None)
        return out

    def _sorted_email_ids(self, dict_):
        return sorted(dict_.keys(), key=_numeric_id_key)

    def _sorted_event_ids(self):
        return sorted(self.events.keys(), key=_numeric_id_key)

    def _sorted_file_ids(self):
        return sorted(self.files.keys(), key=_numeric_id_key)

    # -- state -------------------------------------------------------------
    def state(self) -> dict:
        if not self._loaded:
            return {
                "inbox": {
                    "account_email": "",
                    "contact_list": [],
                    "emails": {},
                    "trash": {},
                    "new_emails": [],
                    "new_trash": [],
                },
                "calendar": {
                    "account_email": "",
                    "current_day": "",
                    "events": {},
                    "new_events": [],
                },
                "cloud_drive": {
                    "account_email": "",
                    "files": {},
                    "new_files": [],
                },
            }

        seed_emails = {}
        for eid in self._email_seed_live_order:
            if eid in self.emails and eid in self._seed_email_ids:
                seed_emails[eid] = self._email_for_state(self.emails[eid], include_id=True)
        for eid in self._sorted_email_ids(self.emails):
            if eid not in self._seed_email_ids:
                continue
            if eid not in seed_emails:
                seed_emails[eid] = self._email_for_state(self.emails[eid], include_id=True)

        seed_origin_email_ids = self._seed_email_ids | self._seed_trash_ids
        seed_trash = {}
        for eid in self._email_seed_trash_order:
            if eid in self.trash and eid in seed_origin_email_ids:
                seed_trash[eid] = self._email_for_state(self.trash[eid], include_id=True)
        for eid in self._sorted_email_ids(self.trash):
            if eid in seed_origin_email_ids and eid not in seed_trash:
                seed_trash[eid] = self._email_for_state(self.trash[eid], include_id=True)

        new_emails = [
            self._email_for_state(self.emails[eid], include_id=False)
            for eid in self._sorted_email_ids(self.emails)
            if eid not in self._seed_email_ids
        ]
        new_emails.sort(key=_canonical_key)

        new_trash = [
            self._email_for_state(self.trash[eid], include_id=False)
            for eid in self._sorted_email_ids(self.trash)
            if eid not in seed_origin_email_ids
        ]
        new_trash.sort(key=_canonical_key)

        seed_events = {}
        for eid in self._event_seed_order:
            if eid in self.events and eid in self._seed_event_ids:
                seed_events[eid] = self._event_for_state(self.events[eid])
        for eid in self._sorted_event_ids():
            if eid in self._seed_event_ids and eid not in seed_events:
                seed_events[eid] = self._event_for_state(self.events[eid])

        new_events = [
            self._event_for_state(self.events[eid], id_override="new")
            for eid in self._sorted_event_ids()
            if eid not in self._seed_event_ids
        ]
        new_events.sort(key=_canonical_key)

        seed_files = {}
        for fid in self._file_seed_order:
            if fid in self.files and self._file_is_seed.get(fid, False):
                seed_files[fid] = self._file_for_state(self.files[fid], include_id=True)
        for fid in self._sorted_file_ids():
            if self._file_is_seed.get(fid, False) and fid not in seed_files:
                seed_files[fid] = self._file_for_state(self.files[fid], include_id=True)

        new_files = [
            self._file_for_state(self.files[fid], include_id=False)
            for fid in self._sorted_file_ids()
            if not self._file_is_seed.get(fid, False)
        ]
        new_files.sort(key=_canonical_key)

        return {
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contact_list),
                "emails": seed_emails,
                "trash": seed_trash,
                "new_emails": new_emails,
                "new_trash": new_trash,
            },
            "calendar": {
                "account_email": self.calendar_account,
                "current_day": self.current_day,
                "events": seed_events,
                "new_events": new_events,
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": seed_files,
                "new_files": new_files,
            },
        }

    # -- call --------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        try:
            # JSON round-trip guarantees the trace field is serialisable even
            # for an odd non-JSON caller value.
            raw_args = json.loads(json.dumps(args, default=str))
        except Exception:
            raw_args = str(args)
        if tool == "<empty-function-name>":
            return {
                "tool": tool,
                "args": raw_args,
                "ok": False,
                "result": "",
                "error": "Empty function name provided. Provide a valid function name.",
            }
        if not isinstance(tool, str) or tool not in _TOOL_SCHEMAS:
            return {
                "tool": tool,
                "args": raw_args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        try:
            norm = _validate_args(tool, args)
            handler = getattr(self, "_tool_" + tool)
            result = handler(**norm)
            return {
                "tool": tool,
                "args": raw_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except _ValidationFailure as exc:
            error = "ValidationError: " + str(exc)
        except _ToolError as exc:
            error = f"{exc.kind}: {exc.message}"
        except Exception as exc:  # never crash
            error = f"{type(exc).__name__}: {exc}"
        return {
            "tool": tool,
            "args": raw_args,
            "ok": False,
            "result": "",
            "error": error,
        }

    # -- email tools -------------------------------------------------------
    def _tool_send_email(self, recipients, subject, body, attachments=None,
                         cc=None, bcc=None):
        attachments = [] if attachments is None else attachments
        cc = [] if cc is None else cc
        bcc = [] if bcc is None else bcc

        rendered_attachments = []
        for att in attachments:
            if "type" not in att:
                raise _ToolError("ValueError", "Attachment must have a 'type' field.")
            typ = att.get("type")
            if typ == "file" or "file_id" in att:
                if "file_id" not in att:
                    raise _ToolError(
                        "ValueError",
                        "Attachment of type 'file' must have a 'file_id' field.",
                    )
                rendered_attachments.append(str(att["file_id"]))
            else:
                if "event_details" not in att:
                    raise _ToolError(
                        "ValueError",
                        "Attachment of type 'event' must have an 'event_details' field.",
                    )
                rendered_attachments.append(
                    _validate_event_details(att["event_details"])
                )

        eid = _next_id(set(self.emails) | set(self.trash))
        rec = {
            "id_": eid,
            "sender": self.inbox_account,
            "recipients": list(recipients),
            "cc": list(cc),
            "bcc": list(bcc),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": rendered_attachments,
        }
        self.emails[eid] = rec
        return self._email_for_read(rec)

    def _tool_delete_email(self, email_id):
        if email_id not in self.emails:
            raise _ToolError("ValueError", f"Email with ID '{email_id}' not found.")
        rec = self.emails.pop(email_id)
        self.trash[email_id] = rec
        return f"Email with id {email_id} deleted successfully."

    def _tool_get_unread_emails(self):
        matches = [
            self.emails[eid]
            for eid in self._sorted_email_ids(self.emails)
            if not self.emails[eid].get("read", False)
        ]
        # Decide: the returned records show the emails as they were before this
        # call (read=False); the stored state is then marked read.
        result = [self._email_for_read(rec) for rec in matches]
        for rec in matches:
            rec["read"] = True
        return result

    def _tool_get_sent_emails(self):
        return [
            self._email_for_read(self.emails[eid])
            for eid in self._sorted_email_ids(self.emails)
            if self.emails[eid].get("status") == "sent"
        ]

    def _tool_get_received_emails(self):
        return [
            self._email_for_read(self.emails[eid])
            for eid in self._sorted_email_ids(self.emails)
            if self.emails[eid].get("status") == "received"
        ]

    def _tool_get_draft_emails(self):
        return [
            self._email_for_read(self.emails[eid])
            for eid in self._sorted_email_ids(self.emails)
            if self.emails[eid].get("status") == "draft"
        ]

    def _tool_search_emails(self, query, sender=None):
        q = query.lower()
        matches = []
        for eid in self._sorted_email_ids(self.emails):
            rec = self.emails[eid]
            if sender is not None:
                if rec.get("sender", "").lower() != sender.lower():
                    continue
            in_subject = q in rec.get("subject", "").lower()
            in_body = q in rec.get("body", "").lower()
            if in_subject or in_body:
                matches.append(self._email_for_read(rec))
        if not matches:
            raise _ToolError("ValueError", "No emails found. Try with a different query.")
        return matches

    def _tool_search_contacts_by_name(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self.contact_list if q in c.get("name", "").lower()]
        if not res:
            raise _ToolError("ValueError", f"Contact with name '{query}' not found.")
        return res

    def _tool_search_contacts_by_email(self, query):
        q = query.lower()
        res = [copy.deepcopy(c) for c in self.contact_list if q in c.get("email", "").lower()]
        if not res:
            raise _ToolError("ValueError", f"Contact with email '{query}' not found.")
        return res

    # -- calendar tools ----------------------------------------------------
    def _tool_get_current_day(self):
        return self.current_day

    def _materialize_events(self, records):
        records = sorted(records, key=lambda r: _numeric_id_key(r.get("id_", "")))
        return [self._event_for_read(r) for r in records]

    def _tool_search_calendar_events(self, query, date=None):
        date_filter = None
        if date is not None:
            date_filter = self._parse_day_strict(date)
        q = query.lower()
        matches = []
        for eid in self._sorted_event_ids():
            ev = self.events[eid]
            if ev.get("status") == "canceled":
                continue
            if date_filter is not None and not str(ev.get("start_time", "")).startswith(date_filter):
                continue
            if q in ev.get("title", "").lower() or q in ev.get("description", "").lower():
                matches.append(ev)
        if not matches:
            raise _ToolError("ValueError", "No events found. Try with a different query.")
        return self._materialize_events(matches)

    def _tool_get_day_calendar_events(self, day):
        day_s = self._parse_day_strict(day)
        matches = [
            self.events[eid]
            for eid in self._sorted_event_ids()
            if self.events[eid].get("status") != "canceled"
            and str(self.events[eid].get("start_time", "")).startswith(day_s)
        ]
        return self._materialize_events(matches)

    @staticmethod
    def _parse_day_strict(value: str) -> str:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise _ToolError(
                "ValueError",
                f"time data '{value}' does not match format '%Y-%m-%d'",
            )
        try:
            dt = datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise _ToolError(
                "ValueError",
                f"time data '{value}' does not match format '%Y-%m-%d'",
            )
        return dt.strftime("%Y-%m-%d")

    def _tool_create_calendar_event(self, title, start_time, end_time,
                                    description="", participants=None,
                                    location=None):
        start_dt = _parse_dt_input(start_time)
        end_dt = _parse_dt_input(end_time)
        participants = [] if participants is None else participants
        eid = _next_id(self.events)
        event_participants = _set_order(list(participants) + [self.calendar_account])
        ev = {
            "id_": eid,
            "title": title,
            "description": description,
            "start_time": _format_dt(start_dt),
            "end_time": _format_dt(end_dt),
            "location": location,
            "participants": event_participants,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[eid] = ev
        self._event_object_ids[id(ev)] = eid

        email_id = _next_id(set(self.emails) | set(self.trash))
        em = {
            "id_": email_id,
            "sender": self.inbox_account,
            "recipients": list(participants) + [self.calendar_account],
            "cc": [],
            "bcc": [],
            "subject": f"Invitation: {title}",
            "body": description,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": [ev],
        }
        self.emails[email_id] = em
        return self._event_for_read(ev)

    def _tool_cancel_calendar_event(self, event_id):
        if event_id not in self.events:
            raise _ToolError("ValueError", f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        ev["status"] = "canceled"
        email_id = _next_id(set(self.emails) | set(self.trash))
        em = {
            "id_": email_id,
            "sender": self.calendar_account,
            "recipients": list(ev.get("participants", [])),
            "cc": [],
            "bcc": [],
            "subject": f"Canceled: '{ev.get('title', '')}'",
            "body": "The event has been canceled.",
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": [ev],
        }
        self.emails[email_id] = em
        return (
            f"Event with ID {event_id} has been canceled and participants "
            "have been notified."
        )

    def _tool_reschedule_calendar_event(self, event_id, new_start_time,
                                        new_end_time=None):
        new_start_dt = _parse_dt_input(new_start_time)
        new_end_dt = None
        if new_end_time is not None:
            new_end_dt = _parse_dt_input(new_end_time)

        if event_id not in self.events:
            raise _ToolError("ValueError", f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        old_start = datetime.strptime(ev["start_time"], "%Y-%m-%dT%H:%M:%S")
        old_end = datetime.strptime(ev["end_time"], "%Y-%m-%dT%H:%M:%S")
        if new_end_dt is None:
            new_end_dt = new_start_dt + (old_end - old_start)
        ev["start_time"] = _format_dt(new_start_dt)
        ev["end_time"] = _format_dt(new_end_dt)

        sd = new_start_dt.strftime("%Y-%m-%d")
        st = new_start_dt.strftime("%H:%M:%S")
        ed = new_end_dt.strftime("%Y-%m-%d")
        et = new_end_dt.strftime("%H:%M:%S")
        # The reference environment has two spaces after the first "on" and
        # writes {event.title} literally (braces included).
        subject = "Rescheduled: '{event.title}'"
        body = (
            "The event has been rescheduled. It will start on  "
            f"{sd} at {st} and end on {ed} at {et}."
        )
        email_id = _next_id(set(self.emails) | set(self.trash))
        em = {
            "id_": email_id,
            "sender": self.calendar_account,
            "recipients": list(ev.get("participants", [])),
            "cc": [],
            "bcc": [],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": [ev],
        }
        self.emails[email_id] = em
        return self._event_for_read(ev)

    def _tool_add_calendar_event_participants(self, event_id, participants,
                                              _normalized_participants=None):
        norm = _normalized_participants if _normalized_participants is not None else list(participants)
        if event_id not in self.events:
            raise _ToolError("ValueError", f"Event with ID '{event_id}' not found.")
        ev = self.events[event_id]
        if not participants:
            return self._event_for_read(ev)

        email_id = _next_id(set(self.emails) | set(self.trash))
        em = {
            "id_": email_id,
            "sender": self.calendar_account,
            "recipients": list(norm),
            "cc": [],
            "bcc": [],
            "subject": f"Invitation: {ev.get('title', '')}",
            "body": ev.get("description", ""),
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": [ev],
        }
        self.emails[email_id] = em
        ev.setdefault("participants", []).extend(list(participants))
        return self._event_for_read(ev)

    # -- drive tools -------------------------------------------------------
    def _tool_append_to_file(self, file_id, content):
        if file_id not in self.files:
            raise _ToolError("ValueError", f"File with ID '{file_id}' not found.")
        rec = self.files[file_id]
        new_content = rec.get("content", "") + content
        rec["content"] = new_content
        rec["size"] = len(new_content)
        rec["last_modified"] = self._now()
        return self._file_for_read(rec)

    def _tool_search_files_by_filename(self, filename):
        q = filename.lower()
        res = [
            self._file_for_read(self.files[fid])
            for fid in self._sorted_file_ids()
            if q in self.files[fid].get("filename", "").lower()
        ]
        return res

    def _tool_create_file(self, filename, content):
        fid = _next_id(self.files.keys())
        rec = {
            "content": content,
            "filename": filename,
            "id_": fid,
            "last_modified": self._now(),
            "owner": self.drive_account,
            "shared_with": {},
            "size": len(content),
        }
        self.files[fid] = rec
        self._file_is_seed[fid] = False
        return self._file_for_read(rec)

    def _tool_delete_file(self, file_id):
        if file_id not in self.files:
            raise _ToolError("ValueError", f"File with ID '{file_id}' not found.")
        rec = self.files.pop(file_id)
        self._file_is_seed.pop(file_id, None)
        return self._file_for_read(rec)

    def _tool_get_file_by_id(self, file_id):
        if file_id not in self.files:
            raise _ToolError("ValueError", f"File with ID '{file_id}' not found.")
        return self._file_for_read(self.files[file_id])

    def _tool_list_files(self):
        return [self._file_for_read(self.files[fid]) for fid in self._sorted_file_ids()]

    def _tool_share_file(self, file_id, email, permission):
        if file_id not in self.files:
            raise _ToolError("ValueError", f"File with ID '{file_id}' not found.")
        rec = self.files[file_id]
        rec.setdefault("shared_with", {})[email] = permission
        return self._file_for_read(rec)

    def _tool_search_files(self, query):
        q = query.lower()
        res = [
            self._file_for_read(self.files[fid])
            for fid in self._sorted_file_ids()
            if q in self.files[fid].get("content", "").lower()
        ]
        if not res:
            raise _ToolError(
                "ValueError",
                f"No files found with the given query ('{query}'). Try a different search term.",
            )
        return res
