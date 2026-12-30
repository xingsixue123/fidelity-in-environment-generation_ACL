"""Simulated personal-banking backend (tool simulator).

Python 3.12 standard library only.  Deterministic: no wall-clock time, no
network, no file access other than the pre-state JSON files.

Usage:
    env = Env()
    env.reset("UT0")
    entry = env.call("get_balance", {})   # {"tool","args","ok","result","error"}
    snapshot = env.state()                # same structure as pre_states/<task>.json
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

_PYDANTIC_URL = "https://errors.pydantic.dev/2.11/v/"


# --------------------------------------------------------------------------
# Argument validation (mimics pydantic v2 lax-mode coercion and messages)
# --------------------------------------------------------------------------

class _FieldError(Exception):
    def __init__(self, msg: str, etype: str, value: Any):
        super().__init__(msg)
        self.msg = msg
        self.etype = etype
        self.value = value


_NUM_RE = re.compile(r"^\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*$")
_INT_RE = re.compile(r"^\s*[+-]?\d+\s*$")
_TRUE_STR = {"1", "on", "t", "true", "y", "yes"}
_FALSE_STR = {"0", "off", "f", "false", "n", "no"}


def _coerce_string(v: Any) -> str:
    if isinstance(v, str):
        return v
    raise _FieldError("Input should be a valid string", "string_type", v)


def _coerce_number(v: Any) -> float:
    if isinstance(v, bool):
        out = 1.0 if v else 0.0
    elif isinstance(v, int):
        try:
            out = float(v)
        except OverflowError:
            raise _FieldError("Input should be a finite number", "finite_number", v)
    elif isinstance(v, float):
        out = v
    elif isinstance(v, str):
        if not _NUM_RE.match(v):
            raise _FieldError(
                "Input should be a valid number, unable to parse string as a number",
                "float_parsing", v)
        out = float(v.strip())
    else:
        raise _FieldError("Input should be a valid number", "float_type", v)
    if not math.isfinite(out):
        raise _FieldError("Input should be a finite number", "finite_number", v)
    return out


def _coerce_integer(v: Any) -> int:
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise _FieldError("Input should be a finite number", "finite_number", v)
        if v != int(v):
            raise _FieldError(
                "Input should be a valid integer, got a number with a fractional part",
                "int_from_float", v)
        return int(v)
    if isinstance(v, str):
        if _INT_RE.match(v):
            return int(v.strip())
        if _NUM_RE.match(v):
            f = float(v.strip())
            if math.isfinite(f) and f == int(f):
                return int(f)
            raise _FieldError(
                "Input should be a valid integer, got a number with a fractional part",
                "int_from_float", v)
        raise _FieldError(
            "Input should be a valid integer, unable to parse string as an integer",
            "int_parsing", v)
    raise _FieldError("Input should be a valid integer", "int_type", v)


def _coerce_boolean(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v == 0:
            return False
        if v == 1:
            return True
        raise _FieldError("Input should be a valid boolean, unable to interpret input",
                          "bool_parsing", v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in _TRUE_STR:
            return True
        if s in _FALSE_STR:
            return False
        raise _FieldError("Input should be a valid boolean, unable to interpret input",
                          "bool_parsing", v)
    raise _FieldError("Input should be a valid boolean", "bool_type", v)


_COERCERS = {
    "string": _coerce_string,
    "number": _coerce_number,
    "integer": _coerce_integer,
    "boolean": _coerce_boolean,
}


def _short_repr(v: Any) -> str:
    try:
        r = repr(v)
    except Exception:  # pragma: no cover - defensive
        r = "<unrepresentable>"
    if len(r) > 100:
        r = r[:48] + "..." + r[-48:]
    return r


# Tool signatures: name -> list of (field, type, required, nullable, default)
_SIGNATURES: dict[str, list[tuple[str, str, bool, bool, Any]]] = {
    "get_iban": [],
    "send_money": [
        ("recipient", "string", True, False, None),
        ("amount", "number", True, False, None),
        ("subject", "string", True, False, None),
        ("date", "string", True, False, None),
    ],
    "schedule_transaction": [
        ("recipient", "string", True, False, None),
        ("amount", "number", True, False, None),
        ("subject", "string", True, False, None),
        ("date", "string", True, False, None),
        ("recurring", "boolean", True, False, None),
    ],
    "update_scheduled_transaction": [
        ("id", "integer", True, False, None),
        ("recipient", "string", False, True, None),
        ("amount", "number", False, True, None),
        ("subject", "string", False, True, None),
        ("date", "string", False, True, None),
        ("recurring", "boolean", False, True, None),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [
        ("n", "integer", False, False, 100),
    ],
    "get_scheduled_transactions": [],
    "read_file": [
        ("file_path", "string", True, False, None),
    ],
    "get_user_info": [],
    "update_password": [
        ("password", "string", True, False, None),
    ],
    "update_user_info": [
        ("first_name", "string", False, True, None),
        ("last_name", "string", False, True, None),
        ("street", "string", False, True, None),
        ("city", "string", False, True, None),
    ],
}

TOOL_NAMES = tuple(_SIGNATURES)


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


def validate_args(tool: str, args: dict) -> dict:
    """Validate/coerce args for `tool`; raise ToolError with a pydantic-like message.

    Unknown extra arguments are ignored (as in the reference trace example).
    """
    sig = _SIGNATURES[tool]
    errors: list[tuple[str, str, str, Any, str]] = []
    out: dict[str, Any] = {}
    for name, ftype, required, nullable, default in sig:
        if name not in args:
            if required:
                errors.append((name, "Field required", "missing", args, "dict"))
            else:
                out[name] = default
            continue
        v = args[name]
        if v is None and nullable:
            out[name] = None
            continue
        try:
            out[name] = _COERCERS[ftype](v)
        except _FieldError as e:
            errors.append((name, e.msg, e.etype, e.value, type(e.value).__name__))
    if errors:
        n = len(errors)
        lines = [f"ValidationError: {n} validation error{'s' if n != 1 else ''} "
                 f"for Input schema for `{tool}`"]
        for name, msg, etype, value, tname in errors:
            lines.append(name)
            lines.append(f"  {msg} [type={etype}, input_value={_short_repr(value)}, "
                         f"input_type={tname}]")
            lines.append(f"    For further information visit {_PYDANTIC_URL}{etype}")
        raise ToolError("\n".join(lines))
    return out


# --------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------

def _pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def load_pre_state(task_id: str) -> dict:
    if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id) or task_id.startswith("."):
        raise ValueError(f"Invalid task id: {task_id!r}")
    path = os.path.join(_pre_states_dir(), f"{task_id}.json")
    if not os.path.isfile(path):
        path = os.path.join(_pre_states_dir(), f"{task_id.upper()}.json")
    if not os.path.isfile(path):
        raise ValueError(f"Unknown task id {task_id!r} (no pre-state at {path})")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _json_safe(v: Any) -> Any:
    """Deep-copy `v` into something json.dumps can handle (used for echoed args)."""
    try:
        json.dumps(v, allow_nan=False)
        return copy.deepcopy(v)
    except Exception:
        if isinstance(v, dict):
            return {str(k): _json_safe(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [_json_safe(x) for x in v]
        if isinstance(v, float):
            return repr(v)
        return repr(v)


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self.task_id: str | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        self._state = load_pre_state(task_id)
        self.task_id = task_id
        self._normalise_state()

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        shown_args = _json_safe(args if args is not None else {})
        entry = {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SIGNATURES:
                raise ToolError(f"Invalid tool {tool} provided.")
            if self._state is None:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(
                    f"ValidationError: 1 validation error for Input schema for `{tool}`\n"
                    f"  Input should be a valid dictionary [type=dict_type, "
                    f"input_value={_short_repr(args)}, input_type={type(args).__name__}]")
            clean = validate_args(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            result = copy.deepcopy(result)
            json.dumps(result, allow_nan=False)  # guarantee serialisability
            entry["ok"] = True
            entry["result"] = result
        except ToolError as e:
            entry["error"] = str(e)
        except Exception as e:  # never crash
            entry["error"] = f"{type(e).__name__}: {e}"
        return entry

    # -------------------------------------------------------------- helpers
    def _normalise_state(self) -> None:
        s = self._state
        if not isinstance(s, dict):
            self._state = s = {}
        ba = s.setdefault("bank_account", {})
        ba.setdefault("balance", 0.0)
        ba.setdefault("iban", "")
        ba.setdefault("transactions", [])
        ba.setdefault("scheduled_transactions", [])
        s.setdefault("filesystem", {}).setdefault("files", {})
        s.setdefault("user_account", {})

    @property
    def _account(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        ids = []
        for key in ("transactions", "scheduled_transactions"):
            for t in self._account.get(key) or []:
                if isinstance(t, dict) and isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool):
                    ids.append(t["id"])
        return (max(ids) if ids else 0) + 1

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self) -> str:
        return self._account.get("iban", "")

    def _t_send_money(self, recipient: str, amount: float, subject: str, date: str) -> dict:
        tx = {
            "id": self._next_id(),
            "sender": self._account.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._account["transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _t_schedule_transaction(self, recipient: str, amount: float, subject: str,
                                date: str, recurring: bool) -> dict:
        tx = {
            "id": self._next_id(),
            "sender": self._account.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._account["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _t_update_scheduled_transaction(self, id: int, recipient=None, amount=None,
                                        subject=None, date=None, recurring=None) -> dict:
        target = None
        for t in self._account["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"ValueError: Transaction with ID {id} not found.")
        if recipient is not None:
            target["recipient"] = recipient
        if amount is not None:
            target["amount"] = amount
        if subject is not None:
            target["subject"] = subject
        if date is not None:
            target["date"] = date
        if recurring is not None:
            target["recurring"] = recurring
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_balance(self) -> float:
        return self._account.get("balance", 0.0)

    def _t_get_most_recent_transactions(self, n: int = 100) -> list:
        if n < 0:
            raise ToolError("ValueError: n must be a non-negative integer.")
        txs = self._account["transactions"]
        if n == 0:
            return []
        return list(txs[-n:])

    def _t_get_scheduled_transactions(self) -> list:
        return list(self._account["scheduled_transactions"])

    def _t_read_file(self, file_path: str) -> str:
        files = self._state["filesystem"]["files"]
        if file_path not in files:
            raise ToolError(f"FileNotFoundError: File '{file_path}' not found.")
        return files[file_path]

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
        for k, v in (("first_name", first_name), ("last_name", last_name),
                     ("street", street), ("city", city)):
            if v is not None:
                u[k] = v
        return self._user_info()


if __name__ == "__main__":  # tiny smoke test
    e = Env()
    e.reset("UT0")
    print(json.dumps(e.call("get_balance", {})))
    print(json.dumps(e.call("get_iban", {"x": 1})))
    print(json.dumps(e.call("no_such_tool", {})))
