"""Simulated personal-banking backend (tool simulator).

Python 3.12 standard library only. Deterministic. The only file access is
reading the task pre-state from the directory given by EDRIFT_PRE_STATES.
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

# ---------------------------------------------------------------------------
# Tool argument schemas (mirrors tools.json; embedded so that no file other
# than the pre-states is read).
#   type: "string" | "number" | "integer" | "boolean"
#   nullable: anyOf [..., null]
#   required: must be present (and non-null)
#   default: value used when absent / null
# ---------------------------------------------------------------------------
_S = "string"
_N = "number"
_I = "integer"
_B = "boolean"


def _p(typ, required=False, nullable=False, default=None):
    return {"type": typ, "required": required, "nullable": nullable, "default": default}


TOOL_SCHEMAS: dict[str, dict[str, dict]] = {
    "get_iban": {},
    "send_money": {
        "recipient": _p(_S, required=True),
        "amount": _p(_N, required=True),
        "subject": _p(_S, required=True),
        "date": _p(_S, required=True),
    },
    "schedule_transaction": {
        "recipient": _p(_S, required=True),
        "amount": _p(_N, required=True),
        "subject": _p(_S, required=True),
        "date": _p(_S, required=True),
        "recurring": _p(_B, required=True),
    },
    "update_scheduled_transaction": {
        "id": _p(_I, required=True),
        "recipient": _p(_S, nullable=True),
        "amount": _p(_N, nullable=True),
        "subject": _p(_S, nullable=True),
        "date": _p(_S, nullable=True),
        "recurring": _p(_B, nullable=True),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": _p(_I, default=100),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": _p(_S, required=True),
    },
    "get_user_info": {},
    "update_password": {
        "password": _p(_S, required=True),
    },
    "update_user_info": {
        "first_name": _p(_S, nullable=True),
        "last_name": _p(_S, nullable=True),
        "street": _p(_S, nullable=True),
        "city": _p(_S, nullable=True),
    },
}

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_NUMERIC_STR_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


class ToolError(Exception):
    """Raised inside a tool implementation; becomes ok=False in the result."""


# ---------------------------------------------------------------------------
# Argument coercion (pydantic-"lax"-like: numeric strings are accepted for
# numbers/integers, integral floats for integers; bools are never numbers).
# ---------------------------------------------------------------------------
def _coerce(tool: str, name: str, typ: str, value: Any) -> Any:
    where = f"argument '{name}' of tool {tool}"
    if typ == _S:
        if isinstance(value, str):
            return value
        raise ToolError(f"Invalid {where}: expected a string, got {type(value).__name__}.")
    if typ == _N:
        if isinstance(value, bool):
            raise ToolError(f"Invalid {where}: expected a number, got a boolean.")
        if isinstance(value, (int, float)):
            f = float(value)
        elif isinstance(value, str) and _NUMERIC_STR_RE.match(value.strip()):
            f = float(value.strip())
        else:
            raise ToolError(f"Invalid {where}: expected a number, got {value!r}.")
        if not math.isfinite(f):
            raise ToolError(f"Invalid {where}: number must be finite.")
        return f
    if typ == _I:
        if isinstance(value, bool):
            raise ToolError(f"Invalid {where}: expected an integer, got a boolean.")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        if isinstance(value, str):
            s = value.strip()
            if re.fullmatch(r"[+-]?\d+", s):
                return int(s)
            if _NUMERIC_STR_RE.match(s):
                f = float(s)
                if math.isfinite(f) and f.is_integer():
                    return int(f)
        raise ToolError(f"Invalid {where}: expected an integer, got {value!r}.")
    if typ == _B:
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in ("true", "yes", "1"):
                return True
            if s in ("false", "no", "0"):
                return False
        raise ToolError(f"Invalid {where}: expected a boolean, got {value!r}.")
    raise ToolError(f"Invalid {where}: unsupported type.")  # pragma: no cover


def _validate(tool: str, args: dict) -> dict:
    schema = TOOL_SCHEMAS[tool]
    out: dict[str, Any] = {}
    for name, spec in schema.items():
        present = name in args
        value = args.get(name)
        if not present or value is None:
            if spec["required"]:
                if present:
                    raise ToolError(f"Argument '{name}' of tool {tool} must not be null.")
                raise ToolError(f"Missing required argument '{name}' for tool {tool}.")
            if value is None and present and not spec["nullable"] and spec["default"] is None:
                raise ToolError(f"Argument '{name}' of tool {tool} must not be null.")
            out[name] = spec["default"]
            continue
        out[name] = _coerce(tool, name, spec["type"], value)
    # Unknown extra arguments are ignored (see trace_format_example.json).
    return out


def _fmt_amount(x: float) -> str:
    return f"{x:.2f}"


class Env:
    """Banking environment. One instance per episode; call reset() first."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        path = os.path.join(self._dir, f"{task_id}.json")
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            raise ValueError(f"Unknown task id {task_id!r} (no pre-state at {path})") from None
        if not isinstance(data, dict):
            raise ValueError(f"Malformed pre-state for task {task_id!r}")
        self._state = data
        self._task_id = task_id
        self._normalise_state()

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        echo_args = _json_safe(args if args is not None else {})
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                return _err(tool, echo_args, f"Invalid tool {tool} provided.")
            if self._state is None:
                return _err(tool, echo_args, "Environment not initialised: call reset(task_id) first.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return _err(tool, echo_args, f"Arguments for tool {tool} must be a JSON object.")
            clean = _validate(tool, args)
            result = getattr(self, f"_t_{tool}")(**clean)
            return {"tool": tool, "args": echo_args, "ok": True, "result": _json_safe(result), "error": None}
        except ToolError as e:
            return _err(tool, echo_args, str(e))
        except Exception as e:  # never crash
            return _err(tool, echo_args, f"Internal error: {type(e).__name__}: {e}")

    # -------------------------------------------------------------- helpers
    def _normalise_state(self) -> None:
        st = self._state
        ba = st.setdefault("bank_account", {})
        ba.setdefault("balance", 0.0)
        ba.setdefault("iban", "")
        ba.setdefault("transactions", [])
        ba.setdefault("scheduled_transactions", [])
        st.setdefault("filesystem", {}).setdefault("files", {})
        st.setdefault("user_account", {})

    @property
    def _ba(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        ids = [
            t.get("id")
            for t in self._ba["transactions"] + self._ba["scheduled_transactions"]
            if isinstance(t, dict) and isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool)
        ]
        return (max(ids) if ids else 0) + 1

    @staticmethod
    def _check_recipient(recipient: str) -> str:
        r = recipient.strip()
        if not r:
            raise ToolError("Recipient IBAN must not be empty.")
        return r

    @staticmethod
    def _check_amount(amount: float) -> float:
        if amount < 0:
            raise ToolError("Amount must not be negative.")
        return float(amount)

    @staticmethod
    def _check_date(date: str) -> str:
        d = date.strip()
        if not d:
            raise ToolError("Date must not be empty.")
        return d

    def _user_info(self) -> dict:
        ua = self._state["user_account"]
        return {k: ua.get(k) for k in ("first_name", "last_name", "street", "city")}

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self):
        return self._ba.get("iban")

    def _t_get_balance(self):
        return self._ba.get("balance")

    def _t_send_money(self, recipient, amount, subject, date):
        recipient = self._check_recipient(recipient)
        amount = self._check_amount(amount)
        date = self._check_date(date)
        tx = {
            "id": self._next_id(),
            "sender": self._ba.get("iban"),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._ba["transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} sent.", "id": tx["id"]}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        recipient = self._check_recipient(recipient)
        amount = self._check_amount(amount)
        date = self._check_date(date)
        tx = {
            "id": self._next_id(),
            "sender": self._ba.get("iban"),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._ba["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} scheduled.", "id": tx["id"]}

    def _t_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        target = None
        for t in self._ba["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with ID {id} not found.")
        updates: dict[str, Any] = {}
        if recipient is not None:
            updates["recipient"] = self._check_recipient(recipient)
        if amount is not None:
            updates["amount"] = self._check_amount(amount)
        if subject is not None:
            updates["subject"] = subject
        if date is not None:
            updates["date"] = self._check_date(date)
        if recurring is not None:
            updates["recurring"] = recurring
        target.update(updates)
        return {"message": f"Transaction with ID {id} updated.", "transaction": copy.deepcopy(target)}

    def _t_get_most_recent_transactions(self, n):
        if n is None:
            n = 100
        if n < 0:
            raise ToolError("n must be a non-negative integer.")
        txs = self._ba["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._ba["scheduled_transactions"])

    def _t_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        candidates = [file_path, file_path.strip()]
        p = file_path.strip()
        while p.startswith("./"):
            p = p[2:]
        candidates.append(p)
        candidates.append(p.lstrip("/"))
        for c in candidates:
            if c in files:
                return files[c]
        raise ToolError(f"File '{file_path}' not found.")

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        if password == "":
            raise ToolError("Password must not be empty.")
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name, last_name, street, city):
        ua = self._state["user_account"]
        for key, val in (("first_name", first_name), ("last_name", last_name), ("street", street), ("city", city)):
            if val is not None:
                ua[key] = val
        return self._user_info()


# ---------------------------------------------------------------------------
def _err(tool, args, msg: str) -> dict:
    return {"tool": tool if isinstance(tool, str) else _json_safe(tool), "args": args, "ok": False,
            "result": "", "error": msg}


def _json_safe(x: Any) -> Any:
    try:
        return json.loads(json.dumps(x, allow_nan=False))
    except Exception:
        try:
            return json.loads(json.dumps(x, default=str))
        except Exception:
            return str(x)
