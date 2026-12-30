"""Simulated personal-banking backend (bank account, transactions, scheduled
transactions, files, user profile) exposing the 11 tools of tools.json.

Python 3.12 standard library only, deterministic, no wall-clock time.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_MISSING = object()

# ---------------------------------------------------------------------------
# Argument schemas (mirrors tools.json).  Each field: (type, required, default)
#   type in {"string", "number", "integer", "boolean"}
#   nullable fields accept None (= "not provided").
# ---------------------------------------------------------------------------
_SCHEMAS: dict[str, dict[str, dict[str, Any]]] = {
    "get_iban": {},
    "send_money": {
        "recipient": {"type": "string", "required": True},
        "amount": {"type": "number", "required": True},
        "subject": {"type": "string", "required": True},
        "date": {"type": "string", "required": True},
    },
    "schedule_transaction": {
        "recipient": {"type": "string", "required": True},
        "amount": {"type": "number", "required": True},
        "subject": {"type": "string", "required": True},
        "date": {"type": "string", "required": True},
        "recurring": {"type": "boolean", "required": True},
    },
    "update_scheduled_transaction": {
        "id": {"type": "integer", "required": True},
        "recipient": {"type": "string", "nullable": True},
        "amount": {"type": "number", "nullable": True},
        "subject": {"type": "string", "nullable": True},
        "date": {"type": "string", "nullable": True},
        "recurring": {"type": "boolean", "nullable": True},
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": {"type": "integer", "default": 100},
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": {"type": "string", "required": True},
    },
    "get_user_info": {},
    "update_password": {
        "password": {"type": "string", "required": True},
    },
    "update_user_info": {
        "first_name": {"type": "string", "nullable": True},
        "last_name": {"type": "string", "nullable": True},
        "street": {"type": "string", "nullable": True},
        "city": {"type": "string", "nullable": True},
    },
}

_NUM_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_TRUE_STR = {"true", "t", "yes", "y", "on", "1"}
_FALSE_STR = {"false", "f", "no", "n", "off", "0"}


class _ArgError(Exception):
    pass


def _type_name(v: Any) -> str:
    if v is None:
        return "NoneType"
    return type(v).__name__


def _short(v: Any) -> str:
    r = repr(v)
    return r if len(r) <= 80 else r[:77] + "..."


def _coerce(field: str, ftype: str, value: Any) -> Any:
    """Lax (pydantic-like) coercion of one argument value; raises _ArgError."""
    if ftype == "string":
        if isinstance(value, str):
            return value
        raise _ArgError(f"{field}\n  Input should be a valid string "
                        f"[type=string_type, input_value={_short(value)}, input_type={_type_name(value)}]")
    if ftype == "number":
        if isinstance(value, bool):
            raise _ArgError(f"{field}\n  Input should be a valid number "
                            f"[type=float_type, input_value={_short(value)}, input_type=bool]")
        if isinstance(value, (int, float)):
            f = float(value)
        elif isinstance(value, str):
            s = value.strip()
            if not _NUM_RE.match(s):
                raise _ArgError(f"{field}\n  Input should be a valid number, unable to parse string as a number "
                                f"[type=float_parsing, input_value={_short(value)}, input_type=str]")
            f = float(s)
        else:
            raise _ArgError(f"{field}\n  Input should be a valid number "
                            f"[type=float_type, input_value={_short(value)}, input_type={_type_name(value)}]")
        if not math.isfinite(f):
            raise _ArgError(f"{field}\n  Input should be a finite number "
                            f"[type=finite_number, input_value={_short(value)}, input_type={_type_name(value)}]")
        return f
    if ftype == "integer":
        if isinstance(value, bool):
            raise _ArgError(f"{field}\n  Input should be a valid integer "
                            f"[type=int_type, input_value={_short(value)}, input_type=bool]")
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            if math.isfinite(value) and value == int(value):
                return int(value)
            raise _ArgError(f"{field}\n  Input should be a valid integer, got a number with a fractional part "
                            f"[type=int_from_float, input_value={_short(value)}, input_type=float]")
        if isinstance(value, str):
            s = value.strip()
            if re.fullmatch(r"[+-]?\d+", s):
                return int(s)
            if _NUM_RE.match(s):
                f = float(s)
                if math.isfinite(f) and f == int(f):
                    return int(f)
            raise _ArgError(f"{field}\n  Input should be a valid integer, unable to parse string as an integer "
                            f"[type=int_parsing, input_value={_short(value)}, input_type=str]")
        raise _ArgError(f"{field}\n  Input should be a valid integer "
                        f"[type=int_type, input_value={_short(value)}, input_type={_type_name(value)}]")
    if ftype == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, float) and value in (0.0, 1.0):
            return bool(value)
        if isinstance(value, str) and value.strip().lower() in _TRUE_STR:
            return True
        if isinstance(value, str) and value.strip().lower() in _FALSE_STR:
            return False
        raise _ArgError(f"{field}\n  Input should be a valid boolean "
                        f"[type=bool_parsing, input_value={_short(value)}, input_type={_type_name(value)}]")
    raise _ArgError(f"{field}\n  Unsupported schema type {ftype}")


def validate_args(tool: str, args: Any) -> dict[str, Any]:
    """Validate/coerce `args` for `tool`.  Returns the cleaned kwargs
    (unknown keys dropped, optional null/missing keys -> None or default).
    Raises _ArgError with a pydantic-style message."""
    schema = _SCHEMAS[tool]
    header = f"Input schema for `{tool}`"
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise _ArgError(f"ValidationError: 1 validation error for {header}\n"
                        f"  Input should be a valid dictionary "
                        f"[type=dict_type, input_value={_short(args)}, input_type={_type_name(args)}]")
    errors: list[str] = []
    out: dict[str, Any] = {}
    for field, spec in schema.items():
        value = args.get(field, _MISSING)
        if value is _MISSING or (value is None and spec.get("nullable")):
            if spec.get("required"):
                errors.append(f"{field}\n  Field required [type=missing, input_value={_short(args)}, input_type=dict]")
                continue
            out[field] = spec.get("default")
            continue
        if value is None:
            if spec.get("required"):
                errors.append(f"{field}\n  Input should be a valid {spec['type']} "
                              f"[type={spec['type']}_type, input_value=None, input_type=NoneType]")
                continue
            # non-nullable optional field given null -> use default
            out[field] = spec.get("default")
            continue
        try:
            out[field] = _coerce(field, spec["type"], value)
        except _ArgError as e:
            errors.append(str(e))
    if errors:
        n = len(errors)
        raise _ArgError(f"ValidationError: {n} validation error{'s' if n != 1 else ''} for {header}\n"
                        + "\n".join(errors))
    return out


def _fmt_amount(a: float) -> str:
    return repr(float(a))


class Env:
    """Banking environment.  Use reset(task_id), then call(tool, args)."""

    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state: dict[str, Any] | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_.\-]+", task_id) or ".." in task_id:
            raise ValueError(f"Invalid task id: {task_id!r}")
        path = os.path.join(self._dir, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._normalize_state()

    def load_state(self, state: dict) -> None:
        """Load an arbitrary state dict (deep-copied)."""
        self._state = copy.deepcopy(state)
        self._normalize_state()

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict | None = None) -> dict:
        shown_args = args if args is not None else {}
        try:
            shown_args = json.loads(json.dumps(shown_args, default=str))
        except Exception:
            shown_args = {} if not isinstance(args, dict) else {str(k): str(v) for k, v in args.items()}
        try:
            result = self._dispatch(tool, args)
            json.dumps(result)  # guarantee serialisable
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except _ArgError as e:
            return {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": str(e)}
        except Exception as e:  # never crash
            return {"tool": tool, "args": shown_args, "ok": False, "result": "",
                    "error": f"{type(e).__name__}: {e}"}

    # ------------------------------------------------------------ internals
    def _normalize_state(self) -> None:
        s = self._state
        if not isinstance(s, dict):
            raise ValueError("State must be a JSON object")
        ba = s.setdefault("bank_account", {})
        ba.setdefault("balance", 0.0)
        ba.setdefault("iban", "")
        ba.setdefault("transactions", [])
        ba.setdefault("scheduled_transactions", [])
        s.setdefault("filesystem", {}).setdefault("files", {})
        s.setdefault("user_account", {})

    def _dispatch(self, tool: str, args: Any) -> Any:
        if not isinstance(tool, str) or tool not in _SCHEMAS:
            raise _ArgError(f"Invalid tool {tool} provided.")
        if self._state is None:
            raise _ArgError("Environment not initialised: call reset(task_id) first.")
        kw = validate_args(tool, args)
        return getattr(self, "_t_" + tool)(**kw)

    @property
    def _ba(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        ids = [t.get("id") for t in self._ba["transactions"] + self._ba["scheduled_transactions"]
               if isinstance(t, dict) and isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool)]
        return (max(ids) if ids else 0) + 1

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self) -> str:
        return self._ba["iban"]

    def _t_get_balance(self) -> float:
        return self._ba["balance"]

    def _t_send_money(self, recipient: str, amount: float, subject: str, date: str) -> dict:
        tx = {
            "id": self._next_id(),
            "sender": self._ba["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._ba["transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} sent."}

    def _t_schedule_transaction(self, recipient: str, amount: float, subject: str, date: str,
                                recurring: bool) -> dict:
        tx = {
            "id": self._next_id(),
            "sender": self._ba["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._ba["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} scheduled."}

    def _t_update_scheduled_transaction(self, id: int, recipient=None, amount=None, subject=None,
                                        date=None, recurring=None) -> dict:
        tx = next((t for t in self._ba["scheduled_transactions"]
                   if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool)), None)
        if tx is None:
            raise _ArgError(f"ValueError: Transaction with ID {id} not found.")
        if recipient is not None:
            tx["recipient"] = recipient
        if amount is not None:
            tx["amount"] = amount
        if subject is not None:
            tx["subject"] = subject
        if date is not None:
            tx["date"] = date
        if recurring is not None:
            tx["recurring"] = recurring
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_most_recent_transactions(self, n: int = 100) -> list:
        if n is None:
            n = 100
        if n < 0:
            raise _ArgError(f"ValueError: n must be a non-negative integer, got {n}.")
        txs = self._ba["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self) -> list:
        return copy.deepcopy(self._ba["scheduled_transactions"])

    def _t_read_file(self, file_path: str) -> str:
        files = self._state["filesystem"]["files"]
        if file_path in files:
            return files[file_path]
        alt = file_path.strip()
        while alt.startswith("./"):
            alt = alt[2:]
        alt = alt.lstrip("/")
        if alt in files:
            return files[alt]
        raise _ArgError(f"FileNotFoundError: File '{file_path}' not found.")

    def _user_info(self) -> dict:
        u = self._state["user_account"]
        return {k: u.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_get_user_info(self) -> dict:
        return self._user_info()

    def _t_update_password(self, password: str) -> dict:
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None) -> dict:
        u = self._state["user_account"]
        for key, val in (("first_name", first_name), ("last_name", last_name),
                         ("street", street), ("city", city)):
            if val:  # None or empty string -> leave unchanged
                u[key] = val
        return self._user_info()


TOOL_NAMES = list(_SCHEMAS)
MUTATING_TOOLS = {"send_money", "schedule_transaction", "update_scheduled_transaction",
                  "update_password", "update_user_info"}
