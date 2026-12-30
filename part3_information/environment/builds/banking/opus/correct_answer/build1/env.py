"""Simulated personal-banking backend (account, transactions, scheduled
transactions, files, user profile) exposing the 11 tools of the spec.

Python standard library only, deterministic, no file access other than the
pre-state JSON files.  See DECISIONS.md for every interpretation choice.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date as _date

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# ---------------------------------------------------------------------------
# Argument schemas (embedded copy of tools.json; the env must not read other
# files than the pre-states).  Each property: (json_type, nullable, default).
# ---------------------------------------------------------------------------
_REQ = object()  # marker: no default -> required

SCHEMAS: dict[str, dict[str, tuple]] = {
    "get_iban": {},
    "send_money": {
        "recipient": ("string", False, _REQ),
        "amount": ("number", False, _REQ),
        "subject": ("string", False, _REQ),
        "date": ("string", False, _REQ),
    },
    "schedule_transaction": {
        "recipient": ("string", False, _REQ),
        "amount": ("number", False, _REQ),
        "subject": ("string", False, _REQ),
        "date": ("string", False, _REQ),
        "recurring": ("boolean", False, _REQ),
    },
    "update_scheduled_transaction": {
        "id": ("integer", False, _REQ),
        "recipient": ("string", True, None),
        "amount": ("number", True, None),
        "subject": ("string", True, None),
        "date": ("string", True, None),
        "recurring": ("boolean", True, None),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": ("integer", False, 100),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": ("string", False, _REQ),
    },
    "get_user_info": {},
    "update_password": {
        "password": ("string", False, _REQ),
    },
    "update_user_info": {
        "first_name": ("string", True, None),
        "last_name": ("string", True, None),
        "street": ("string", True, None),
        "city": ("string", True, None),
    },
}

_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$")
_DATE_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)
_TRUE_STR = {"true", "1", "yes", "y", "on", "t"}
_FALSE_STR = {"false", "0", "no", "n", "off", "f"}
_USER_PUBLIC_FIELDS = ("first_name", "last_name", "street", "city")


class ToolError(Exception):
    """Raised inside tool implementations; becomes ok=False + error string."""


# ---------------------------------------------------------------------------
# Value coercion (lax, pydantic-like)
# ---------------------------------------------------------------------------
def _coerce(name: str, typ: str, value):
    if typ == "string":
        if isinstance(value, str):
            return value
        raise ToolError(f"Invalid argument '{name}': expected a string, got {type(value).__name__}.")
    if typ == "number":
        if isinstance(value, bool):
            raise ToolError(f"Invalid argument '{name}': expected a number, got a boolean.")
        if isinstance(value, (int, float)):
            v = float(value)
        elif isinstance(value, str):
            s = value.strip().replace("_", "")
            try:
                v = float(s)
            except ValueError:
                raise ToolError(f"Invalid argument '{name}': expected a number, got '{value}'.")
        else:
            raise ToolError(f"Invalid argument '{name}': expected a number, got {type(value).__name__}.")
        if math.isnan(v) or math.isinf(v):
            raise ToolError(f"Invalid argument '{name}': expected a finite number.")
        return v
    if typ == "integer":
        if isinstance(value, bool):
            raise ToolError(f"Invalid argument '{name}': expected an integer, got a boolean.")
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            if math.isfinite(value) and value == int(value):
                return int(value)
            raise ToolError(f"Invalid argument '{name}': expected an integer, got {value}.")
        if isinstance(value, str):
            s = value.strip()
            if re.fullmatch(r"[+-]?\d+", s):
                return int(s)
            try:
                f = float(s)
            except ValueError:
                f = None
            if f is not None and math.isfinite(f) and f == int(f):
                return int(f)
            raise ToolError(f"Invalid argument '{name}': expected an integer, got '{value}'.")
        raise ToolError(f"Invalid argument '{name}': expected an integer, got {type(value).__name__}.")
    if typ == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in _TRUE_STR:
                return True
            if s in _FALSE_STR:
                return False
        raise ToolError(f"Invalid argument '{name}': expected a boolean, got {value!r}.")
    raise ToolError(f"Invalid argument '{name}'.")  # pragma: no cover


def _validate_args(tool: str, args: dict) -> dict:
    schema = SCHEMAS[tool]
    clean = {}
    for name, (typ, nullable, default) in schema.items():
        if name not in args:
            if default is _REQ:
                raise ToolError(f"Missing required argument '{name}' for tool '{tool}'.")
            clean[name] = default
            continue
        value = args[name]
        if value is None:
            if nullable:
                clean[name] = None
                continue
            if default is not _REQ:
                clean[name] = default
                continue
            raise ToolError(f"Invalid argument '{name}': must not be null.")
        clean[name] = _coerce(name, typ, value)
    # Unknown extra arguments are ignored (see trace_format_example.json).
    return clean


# ---------------------------------------------------------------------------
# Domain helpers
# ---------------------------------------------------------------------------
def _norm_iban(value: str, field: str = "recipient") -> str:
    iban = re.sub(r"\s+", "", value).upper()
    if not _IBAN_RE.match(iban):
        raise ToolError(
            f"Invalid {field} '{value}': expected an IBAN (2-letter country code, "
            f"2 check digits, then letters/digits)."
        )
    return iban


def _norm_amount(value: float) -> float:
    amount = round(float(value), 2)
    if amount <= 0:
        raise ToolError(f"Invalid amount {value}: the amount must be positive (at least 0.01).")
    return amount


def _norm_date(value: str, field: str = "date") -> str:
    s = value.strip()
    m = _DATE_RE.match(s)
    if not m:
        raise ToolError(f"Invalid {field} '{value}': expected an ISO date in the format YYYY-MM-DD.")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        dt = _date(y, mo, d)
    except ValueError:
        raise ToolError(f"Invalid {field} '{value}': not a valid calendar date.")
    if m.group(4) is not None:
        hh, mm = int(m.group(4)), int(m.group(5))
        ss = int(m.group(6)) if m.group(6) is not None else 0
        if hh > 23 or mm > 59 or ss > 59:
            raise ToolError(f"Invalid {field} '{value}': not a valid time of day.")
    return dt.isoformat()


def _json_safe(obj):
    try:
        return json.loads(json.dumps(obj))
    except (TypeError, ValueError):
        if isinstance(obj, dict):
            return {str(k): _json_safe(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_json_safe(v) for v in obj]
        return repr(obj)


def _fmt_amount(a: float) -> str:
    return f"{a:.2f}"


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state: dict | None = None
        self.task_id: str | None = None

    # -- lifecycle ---------------------------------------------------------
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        path = os.path.join(self._dir, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        self._state = state
        self.task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    # -- dispatch ----------------------------------------------------------
    def call(self, tool, args=None) -> dict:
        safe_args = _json_safe(args) if args is not None else {}
        out = {"tool": tool if isinstance(tool, str) else _json_safe(tool),
               "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if self._state is None:
                raise ToolError("The environment has not been initialised (call reset first).")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(f"Invalid arguments for tool '{tool}': expected a JSON object.")
            clean = _validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            out["ok"] = True
            out["result"] = _json_safe(result)
            out["error"] = None
        except ToolError as exc:
            out["ok"] = False
            out["result"] = ""
            out["error"] = str(exc)
        except Exception as exc:  # never crash
            out["ok"] = False
            out["result"] = ""
            out["error"] = f"Internal error while executing '{tool}': {type(exc).__name__}: {exc}"
        return out

    # -- state accessors ---------------------------------------------------
    @property
    def _bank(self) -> dict:
        bank = self._state.setdefault("bank_account", {})
        bank.setdefault("transactions", [])
        bank.setdefault("scheduled_transactions", [])
        return bank

    @property
    def _user(self) -> dict:
        return self._state.setdefault("user_account", {})

    @property
    def _files(self) -> dict:
        return self._state.setdefault("filesystem", {}).setdefault("files", {})

    def _next_id(self) -> int:
        ids = [0]
        for key in ("transactions", "scheduled_transactions"):
            for t in self._bank.get(key, []):
                if isinstance(t, dict) and isinstance(t.get("id"), int):
                    ids.append(t["id"])
        return max(ids) + 1

    def _own_iban(self) -> str:
        return str(self._bank.get("iban", ""))

    # -- tools -------------------------------------------------------------
    def _t_get_iban(self):
        return self._own_iban()

    def _t_get_balance(self):
        return self._bank.get("balance", 0.0)

    def _t_get_user_info(self):
        return {k: self._user.get(k) for k in _USER_PUBLIC_FIELDS}

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _t_get_most_recent_transactions(self, n):
        if n < 0:
            raise ToolError("Invalid argument 'n': must be a non-negative integer.")
        txs = self._bank["transactions"]
        order = sorted(range(len(txs)),
                       key=lambda i: (str(txs[i].get("date", "")) if isinstance(txs[i], dict) else "", i))
        if n == 0:
            return []
        return [copy.deepcopy(txs[i]) for i in order[-n:]]

    def _new_transaction(self, recipient, amount, subject, date, recurring):
        own = self._own_iban()
        recipient_n = _norm_iban(recipient)
        if own and recipient_n == own.upper():
            raise ToolError("Invalid recipient: cannot send money to your own account.")
        return {
            "id": self._next_id(),
            "sender": own,
            "recipient": recipient_n,
            "amount": _norm_amount(amount),
            "subject": subject,
            "date": _norm_date(date),
            "recurring": bool(recurring),
        }

    def _t_send_money(self, recipient, amount, subject, date):
        tx = self._new_transaction(recipient, amount, subject, date, False)
        self._bank["transactions"].append(tx)
        bal = self._bank.get("balance", 0.0)
        if isinstance(bal, (int, float)) and not isinstance(bal, bool):
            self._bank["balance"] = round(float(bal) - tx["amount"], 2)
        return {
            "message": f"Transaction to {tx['recipient']} for {_fmt_amount(tx['amount'])} sent.",
            "transaction": copy.deepcopy(tx),
        }

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        tx = self._new_transaction(recipient, amount, subject, date, recurring)
        self._bank["scheduled_transactions"].append(tx)
        return {
            "message": f"Transaction to {tx['recipient']} for {_fmt_amount(tx['amount'])} scheduled.",
            "transaction": copy.deepcopy(tx),
        }

    def _t_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        target = None
        for t in self._bank["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id:
                target = t
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with ID {id} not found.")
        updates = {}
        if recipient is not None:
            r = _norm_iban(recipient)
            if r == self._own_iban().upper():
                raise ToolError("Invalid recipient: cannot send money to your own account.")
            updates["recipient"] = r
        if amount is not None:
            updates["amount"] = _norm_amount(amount)
        if subject is not None:
            updates["subject"] = subject
        if date is not None:
            updates["date"] = _norm_date(date)
        if recurring is not None:
            updates["recurring"] = bool(recurring)
        target.update(updates)  # all validated before any mutation
        return {"message": f"Transaction with ID {id} updated.", "transaction": copy.deepcopy(target)}

    def _t_read_file(self, file_path):
        files = self._files
        if file_path in files:
            return files[file_path]
        p = file_path.strip()
        candidates = [p]
        stripped = re.sub(r"^(?:\./|/)+", "", p)
        candidates.append(stripped)
        candidates.append(os.path.basename(p.rstrip("/")))
        for c in candidates:
            if c in files:
                return files[c]
        raise ToolError(f"File not found: '{file_path}'.")

    def _t_update_password(self, password):
        if password == "" or password.strip() == "":
            raise ToolError("Invalid password: the password must not be empty.")
        self._user["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name, last_name, street, city):
        updates = {}
        for key, val in (("first_name", first_name), ("last_name", last_name),
                         ("street", street), ("city", city)):
            if val is None:
                continue
            v = val.strip()
            if not v:
                raise ToolError(f"Invalid argument '{key}': must not be empty.")
            updates[key] = v
        self._user.update(updates)
        return {k: self._user.get(k) for k in _USER_PUBLIC_FIELDS}
