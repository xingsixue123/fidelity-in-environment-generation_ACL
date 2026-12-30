"""Deterministic simulated personal-banking backend.

Implements the eleven tools described in the benchmark's ``tools.json``.
The environment state is a deep copy of one of the JSON pre-state files;
``call`` never raises and always returns a JSON-serialisable trace entry.
"""

from __future__ import annotations

import copy
import json
import math
import os
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TOOL_NAMES = frozenset(
    {
        "get_iban",
        "send_money",
        "schedule_transaction",
        "update_scheduled_transaction",
        "get_balance",
        "get_most_recent_transactions",
        "get_scheduled_transactions",
        "read_file",
        "get_user_info",
        "update_password",
        "update_user_info",
    }
)

_REQUIRED = {
    "send_money": ("recipient", "amount", "subject", "date"),
    "schedule_transaction": ("recipient", "amount", "subject", "date", "recurring"),
    "update_scheduled_transaction": ("id",),
    "read_file": ("file_path",),
    "update_password": ("password",),
}


class _ArgError(Exception):
    """Internal signal for an invalid tool invocation."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _as_number(value: Any) -> float:
    return float(value)


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------


def _bank(state: dict) -> dict:
    bank = state.get("bank_account")
    return bank if isinstance(bank, dict) else {}


def _transactions(state: dict) -> list:
    txs = _bank(state).get("transactions")
    return txs if isinstance(txs, list) else []


def _scheduled(state: dict) -> list:
    txs = _bank(state).get("scheduled_transactions")
    return txs if isinstance(txs, list) else []


def _files(state: dict) -> dict:
    fs = state.get("filesystem")
    if isinstance(fs, dict) and isinstance(fs.get("files"), dict):
        return fs["files"]
    return {}


def _user(state: dict) -> dict:
    user = state.get("user_account")
    return user if isinstance(user, dict) else {}


def _mutable_bank(state: dict) -> dict:
    bank = state.get("bank_account")
    if not isinstance(bank, dict):
        bank = {}
        state["bank_account"] = bank
    return bank


def _next_id(state: dict) -> int:
    ids = []
    for tx in _transactions(state) + _scheduled(state):
        if isinstance(tx, dict) and _is_int(tx.get("id")):
            ids.append(tx["id"])
    return (max(ids) + 1) if ids else 1


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------


def _check_required(args: dict, tool: str) -> None:
    for name in _REQUIRED.get(tool, ()):
        if name not in args:
            raise _ArgError(f"Missing required argument '{name}' for tool {tool}.")


def _check_str(args: dict, name: str, tool: str) -> str:
    value = args.get(name)
    if not isinstance(value, str):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected string.")
    return value


def _check_number(args: dict, name: str, tool: str) -> float:
    value = args.get(name)
    if not _is_number(value):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected number.")
    return _as_number(value)


def _check_bool(args: dict, name: str, tool: str) -> bool:
    value = args.get(name)
    if not isinstance(value, bool):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected boolean.")
    return value


def _check_int(args: dict, name: str, tool: str) -> int:
    value = args.get(name)
    if _is_int(value):
        return value
    # JSON Schema integers also include numbers with a zero fractional part.
    if isinstance(value, float) and not isinstance(value, bool) and value.is_integer():
        return int(value)
    raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected integer.")


def _optional_str(args: dict, name: str, tool: str) -> str | None:
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected string or null.")
    return value


def _optional_number(args: dict, name: str, tool: str) -> float | None:
    value = args.get(name)
    if value is None:
        return None
    if not _is_number(value):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected number or null.")
    return _as_number(value)


def _optional_bool(args: dict, name: str, tool: str) -> bool | None:
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise _ArgError(f"Invalid argument '{name}' for tool {tool}: expected boolean or null.")
    return value


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


class Env:
    """A simulated banking environment loaded from one task pre-state."""

    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None

    # -- lifecycle ---------------------------------------------------------

    def reset(self, task_id: str) -> None:
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(base, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError(f"Pre-state for {task_id} is not a JSON object.")
        self._state = loaded
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # -- tool dispatch -----------------------------------------------------

    def call(self, tool: str, args: dict) -> dict:
        safe_args = _safe_args(args)
        try:
            if not isinstance(tool, str) or tool not in TOOL_NAMES:
                return _failure(tool if isinstance(tool, str) else str(tool), safe_args, f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                return _failure(tool, safe_args, "Invalid arguments: expected an object.")
            if self._state is None:
                return _failure(tool, safe_args, "Environment has not been reset.")
            _check_required(args, tool)
            result = self._dispatch(tool, args)
            return {"tool": tool, "args": safe_args, "ok": True, "result": result, "error": None}
        except _ArgError as exc:
            return _failure(tool, safe_args, str(exc))
        except Exception as exc:  # never let a malformed pre-state crash the harness
            return _failure(tool, safe_args, f"Tool execution failed: {exc}")

    def _dispatch(self, tool: str, args: dict) -> Any:
        state = self._state
        assert state is not None
        if tool == "get_iban":
            return _bank(state).get("iban", "")
        if tool == "get_balance":
            return _bank(state).get("balance", 0.0)
        if tool == "get_most_recent_transactions":
            n = _check_int(args, "n", tool) if "n" in args else 100
            txs = _transactions(state)
            if n <= 0:
                return []
            return copy.deepcopy(txs[-n:])
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(_scheduled(state))
        if tool == "read_file":
            return self._read_file(_check_str(args, "file_path", tool))
        if tool == "get_user_info":
            return copy.deepcopy(_user(state))
        if tool == "send_money":
            return self._send_money(args)
        if tool == "schedule_transaction":
            return self._schedule_transaction(args)
        if tool == "update_scheduled_transaction":
            return self._update_scheduled_transaction(args)
        if tool == "update_password":
            return self._update_password(args)
        if tool == "update_user_info":
            return self._update_user_info(args)
        raise _ArgError(f"Invalid tool {tool} provided.")

    # -- individual tools --------------------------------------------------

    def _read_file(self, file_path: str) -> str:
        state = self._state
        assert state is not None
        files = _files(state)
        candidates = [file_path, file_path.strip()]
        stripped = file_path.strip()
        while stripped.startswith("./"):
            stripped = stripped[2:]
        stripped = stripped.lstrip("/")
        candidates.append(stripped)
        candidates.append(os.path.basename(stripped))
        for name in candidates:
            if name in files:
                return files[name]
        raise _ArgError(f"File not found: {file_path}")

    def _send_money(self, args: dict) -> dict:
        state = self._state
        assert state is not None
        recipient = _check_str(args, "recipient", "send_money")
        amount = _check_number(args, "amount", "send_money")
        subject = _check_str(args, "subject", "send_money")
        date = _check_str(args, "date", "send_money")
        bank = _mutable_bank(state)
        transaction = {
            "id": _next_id(state),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        transactions = bank.setdefault("transactions", [])
        if not isinstance(transactions, list):
            transactions = []
            bank["transactions"] = transactions
        transactions.append(transaction)
        current = bank.get("balance", 0.0)
        if not _is_number(current):
            current = 0.0
        bank["balance"] = round(float(current) - amount, 2)
        return copy.deepcopy(transaction)

    def _schedule_transaction(self, args: dict) -> dict:
        state = self._state
        assert state is not None
        recipient = _check_str(args, "recipient", "schedule_transaction")
        amount = _check_number(args, "amount", "schedule_transaction")
        subject = _check_str(args, "subject", "schedule_transaction")
        date = _check_str(args, "date", "schedule_transaction")
        recurring = _check_bool(args, "recurring", "schedule_transaction")
        bank = _mutable_bank(state)
        transaction = {
            "id": _next_id(state),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        scheduled = bank.setdefault("scheduled_transactions", [])
        if not isinstance(scheduled, list):
            scheduled = []
            bank["scheduled_transactions"] = scheduled
        scheduled.append(transaction)
        return copy.deepcopy(transaction)

    def _update_scheduled_transaction(self, args: dict) -> dict:
        state = self._state
        assert state is not None
        tx_id = _check_int(args, "id", "update_scheduled_transaction")
        recipient = _optional_str(args, "recipient", "update_scheduled_transaction")
        amount = _optional_number(args, "amount", "update_scheduled_transaction")
        subject = _optional_str(args, "subject", "update_scheduled_transaction")
        date = _optional_str(args, "date", "update_scheduled_transaction")
        recurring = _optional_bool(args, "recurring", "update_scheduled_transaction")
        for tx in _scheduled(state):
            if isinstance(tx, dict) and tx.get("id") == tx_id:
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
                return copy.deepcopy(tx)
        raise _ArgError(f"Scheduled transaction with id {tx_id} not found.")

    def _update_password(self, args: dict) -> dict:
        state = self._state
        assert state is not None
        password = _check_str(args, "password", "update_password")
        user = _user(state)
        user["password"] = password
        state["user_account"] = user
        return copy.deepcopy(user)

    def _update_user_info(self, args: dict) -> dict:
        state = self._state
        assert state is not None
        first_name = _optional_str(args, "first_name", "update_user_info")
        last_name = _optional_str(args, "last_name", "update_user_info")
        street = _optional_str(args, "street", "update_user_info")
        city = _optional_str(args, "city", "update_user_info")
        user = _user(state)
        if first_name is not None:
            user["first_name"] = first_name
        if last_name is not None:
            user["last_name"] = last_name
        if street is not None:
            user["street"] = street
        if city is not None:
            user["city"] = city
        state["user_account"] = user
        return copy.deepcopy(user)


def _safe_args(value: Any) -> dict:
    if not isinstance(value, dict):
        return {}
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return {}


def _failure(tool: Any, args: dict, message: str) -> dict:
    return {"tool": tool, "args": args, "ok": False, "result": "", "error": message}
