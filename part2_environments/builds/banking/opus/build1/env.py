"""Simulated personal-banking backend (account, transactions, scheduled
transactions, files, user profile) exposing the 11 tools of tools.json.

Usage:
    env = Env()
    env.reset("UT0")
    env.call("get_balance", {})  -> {"tool", "args", "ok", "result", "error"}
    env.state()                  -> full JSON state (same structure as pre-states)

Python standard library only, deterministic, no wall-clock time.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ---------------------------------------------------------------------------
# Tool argument schemas (mirrors tools.json; embedded so that no file other
# than the pre-states is read).
# Each parameter: (name, type, required, nullable, default)
# ---------------------------------------------------------------------------
_P = tuple
_SCHEMAS: dict[str, list[_P]] = {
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

_TRUE_STRINGS = {"true", "t", "yes", "y", "on", "1"}
_FALSE_STRINGS = {"false", "f", "no", "n", "off", "0"}


class _ArgError(Exception):
    pass


def _coerce(tool: str, name: str, typ: str, value):
    """Lax (pydantic-like) coercion of one argument value to its schema type."""
    where = f"argument '{name}' of {tool}"
    if typ == "string":
        if isinstance(value, str):
            return value
        raise _ArgError(f"Invalid {where}: expected a string, got {type(value).__name__}.")
    if typ == "number":
        if isinstance(value, bool):
            raise _ArgError(f"Invalid {where}: expected a number, got a boolean.")
        if isinstance(value, (int, float)):
            out = float(value)
        elif isinstance(value, str):
            try:
                out = float(value.strip())
            except ValueError:
                raise _ArgError(f"Invalid {where}: expected a number, got '{value}'.") from None
        else:
            raise _ArgError(f"Invalid {where}: expected a number, got {type(value).__name__}.")
        if not math.isfinite(out):
            raise _ArgError(f"Invalid {where}: the number must be finite.")
        return out
    if typ == "integer":
        if isinstance(value, bool):
            raise _ArgError(f"Invalid {where}: expected an integer, got a boolean.")
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            if math.isfinite(value) and value.is_integer():
                return int(value)
            raise _ArgError(f"Invalid {where}: expected an integer, got {value}.")
        if isinstance(value, str):
            s = value.strip()
            if re.fullmatch(r"[+-]?\d+", s):
                return int(s)
            raise _ArgError(f"Invalid {where}: expected an integer, got '{value}'.")
        raise _ArgError(f"Invalid {where}: expected an integer, got {type(value).__name__}.")
    if typ == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            s = value.strip().lower()
            if s in _TRUE_STRINGS:
                return True
            if s in _FALSE_STRINGS:
                return False
        raise _ArgError(f"Invalid {where}: expected a boolean, got {value!r}.")
    raise _ArgError(f"Invalid {where}: unsupported type {typ}.")  # pragma: no cover


def _validate(tool: str, args: dict) -> dict:
    """Validate/coerce args against the tool schema. Unknown extra arguments
    are ignored (as in the reference trace example)."""
    out = {}
    for name, typ, required, nullable, default in _SCHEMAS[tool]:
        if name not in args:
            if required:
                raise _ArgError(f"Missing required argument '{name}' for {tool}.")
            out[name] = default
            continue
        value = args[name]
        if value is None:
            if nullable:
                out[name] = None
                continue
            if not required:  # optional non-nullable (n): null -> default
                out[name] = default
                continue
            raise _ArgError(f"Invalid argument '{name}' of {tool}: value must not be null.")
        out[name] = _coerce(tool, name, typ, value)
    return out


def _fmt_amount(x: float) -> str:
    return repr(float(x))


class Env:
    """Banking environment. One instance = one episode at a time."""

    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", task_id) or ".." in task_id:
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        # make sure the containers we rely on exist
        state.setdefault("bank_account", {})
        ba = state["bank_account"]
        ba.setdefault("balance", 0.0)
        ba.setdefault("iban", "")
        ba.setdefault("transactions", [])
        ba.setdefault("scheduled_transactions", [])
        state.setdefault("filesystem", {}).setdefault("files", {})
        state.setdefault("user_account", {})
        self._state = state
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echo_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:  # pragma: no cover - non-copyable junk
            echo_args = args
        entry = {"tool": tool, "args": echo_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if self._state is None:
                entry["error"] = "Environment not initialised: call reset(task_id) first."
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = f"Arguments for {tool} must be a JSON object."
                return entry
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            # guarantee JSON-serialisable output
            json.dumps(result)
            entry["ok"] = True
            entry["result"] = result
            return entry
        except _ArgError as exc:
            entry["error"] = str(exc)
            return entry
        except Exception as exc:  # never crash
            entry["error"] = f"{type(exc).__name__}: {exc}"
            entry["ok"] = False
            entry["result"] = ""
            return entry

    # ------------------------------------------------------------ helpers
    @property
    def _ba(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        ids = []
        for t in list(self._ba.get("transactions", [])) + list(self._ba.get("scheduled_transactions", [])):
            v = t.get("id") if isinstance(t, dict) else None
            if isinstance(v, int) and not isinstance(v, bool):
                ids.append(v)
        return (max(ids) if ids else 0) + 1

    @staticmethod
    def _check_recipient(recipient: str) -> str:
        if not recipient.strip():
            raise _ArgError("Invalid argument 'recipient': the recipient IBAN must not be empty.")
        return recipient

    @staticmethod
    def _check_amount(amount: float) -> float:
        if amount < 0:
            raise _ArgError("Invalid argument 'amount': the amount must not be negative.")
        return amount

    def _user_info(self) -> dict:
        ua = self._state["user_account"]
        return {
            "first_name": ua.get("first_name"),
            "last_name": ua.get("last_name"),
            "street": ua.get("street"),
            "city": ua.get("city"),
        }

    # -------------------------------------------------------------- tools
    def _t_get_iban(self):
        return self._ba.get("iban", "")

    def _t_send_money(self, recipient, amount, subject, date):
        self._check_recipient(recipient)
        self._check_amount(amount)
        own = self._ba.get("iban", "")
        tx = {
            "id": self._next_id(),
            "sender": own,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._ba["transactions"].append(tx)
        if re.sub(r"\s+", "", recipient).upper() != re.sub(r"\s+", "", own).upper():
            try:
                self._ba["balance"] = round(float(self._ba.get("balance", 0.0)) - amount, 2)
            except (TypeError, ValueError):
                pass
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} sent.", "id": tx["id"]}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        self._check_recipient(recipient)
        self._check_amount(amount)
        tx = {
            "id": self._next_id(),
            "sender": self._ba.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._ba["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} scheduled.", "id": tx["id"]}

    def _t_update_scheduled_transaction(self, id, recipient=None, amount=None, subject=None, date=None, recurring=None):
        target = None
        for t in self._ba["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise _ArgError(f"Scheduled transaction with ID {id} not found.")
        if recipient is not None:
            self._check_recipient(recipient)
        if amount is not None:
            self._check_amount(amount)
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

    def _t_get_balance(self):
        return self._ba.get("balance", 0.0)

    def _t_get_most_recent_transactions(self, n=100):
        if n < 0:
            raise _ArgError("Invalid argument 'n': must be a non-negative integer.")
        txs = self._ba["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._ba["scheduled_transactions"])

    def _t_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        if file_path in files:
            return files[file_path]
        key = file_path.strip()
        while key.startswith("./"):
            key = key[2:]
        key = key.lstrip("/")
        if key in files:
            return files[key]
        raise _ArgError(f"File '{file_path}' not found.")

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        ua = self._state["user_account"]
        if first_name is not None:
            ua["first_name"] = first_name
        if last_name is not None:
            ua["last_name"] = last_name
        if street is not None:
            ua["street"] = street
        if city is not None:
            ua["city"] = city
        return self._user_info()
