"""Simulated personal-banking backend for the EDrift evaluation environment.

The environment is a thin, deterministic, in-memory tool simulator. It is
initialised from one of the JSON pre-states shipped with the task suite and
exposes the eleven banking tools described in ``tools.json``.

Only the Python standard library is used and no wall-clock time or network
access is consulted.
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


class ToolError(Exception):
    """Raised for an invalid tool invocation."""


class Env:
    """A reset-able simulation of the personal-banking backend."""

    def __init__(self) -> None:
        self._data: dict[str, Any] | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        """Load ``<pre_states>/<task_id>.json`` (dir from EDRIFT_PRE_STATES)."""
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("task_id must be a non-empty string")
        clean = task_id[:-5] if task_id.endswith(".json") else task_id
        clean = os.path.basename(clean)
        base = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        path = os.path.join(base, clean + ".json")
        with open(path, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if not isinstance(loaded, dict):
            raise ValueError(f"pre-state for {task_id!r} is not a JSON object")
        self._data = loaded
        self._task_id = task_id

    def state(self) -> dict:
        """Return a deep copy of the full JSON state."""
        if self._data is None:
            return {}
        return copy.deepcopy(self._data)

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        """Execute one tool call and return a trace-shaped result record."""
        try:
            original_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            original_args = args
        try:
            if not isinstance(tool, str):
                return self._error(tool, original_args, "Invalid tool provided.")
            handler = self._HANDLERS.get(tool)
            if handler is None:
                return self._error(
                    tool, original_args, f"Invalid tool {tool} provided."
                )
            if self._data is None:
                return self._error(
                    tool, original_args, "Environment has not been reset."
                )
            if not isinstance(args, dict):
                return self._error(
                    tool, original_args, "Arguments must be a JSON object."
                )
            result = handler(self, args)
            return {
                "tool": tool,
                "args": original_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return self._error(tool, original_args, str(exc))
        except Exception as exc:  # pragma: no cover - defensive, never crash
            return self._error(tool, original_args, f"Internal error: {exc}")

    @staticmethod
    def _error(tool: Any, args: Any, message: str) -> dict:
        return {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": message,
        }

    # ------------------------------------------------------------------
    # Accessors / helpers
    # ------------------------------------------------------------------
    @property
    def _bank(self) -> dict:
        assert self._data is not None
        return self._data["bank_account"]

    @property
    def _files(self) -> dict:
        assert self._data is not None
        return self._data["filesystem"]["files"]

    @property
    def _user(self) -> dict:
        assert self._data is not None
        return self._data["user_account"]

    @property
    def _iban(self) -> str:
        return str(self._bank.get("iban", ""))

    def _next_id(self) -> int:
        ids = [t.get("id") for t in self._bank.get("transactions", [])]
        ids += [t.get("id") for t in self._bank.get("scheduled_transactions", [])]
        numeric = [i for i in ids if isinstance(i, int) and not isinstance(i, bool)]
        return (max(numeric) + 1) if numeric else 1

    # ------------------------------------------------------------------
    # Tool implementations
    # ------------------------------------------------------------------
    def _get_iban(self, args: dict) -> str:
        return self._iban

    def _get_balance(self, args: dict) -> float:
        return self._bank.get("balance", 0.0)

    def _get_scheduled_transactions(self, args: dict) -> list:
        return copy.deepcopy(self._bank.get("scheduled_transactions", []))

    def _get_user_info(self, args: dict) -> dict:
        return copy.deepcopy(self._user)

    def _send_money(self, args: dict) -> dict:
        recipient = _req_str(args, "recipient")
        amount = _req_number(args, "amount")
        subject = _req_str(args, "subject", allow_empty=True)
        date = _req_str(args, "date")
        if amount <= 0:
            raise ToolError("Argument 'amount' must be greater than zero.")

        transaction = {
            "id": self._next_id(),
            "sender": self._iban,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._bank.setdefault("transactions", []).append(transaction)
        self._bank["balance"] = round(
            float(self._bank.get("balance", 0.0)) - float(amount), 2
        )
        return {
            "message": "Transaction sent successfully.",
            "transaction_id": transaction["id"],
        }

    def _schedule_transaction(self, args: dict) -> dict:
        recipient = _req_str(args, "recipient")
        amount = _req_number(args, "amount")
        subject = _req_str(args, "subject", allow_empty=True)
        date = _req_str(args, "date")
        recurring = _req_bool(args, "recurring")
        if amount <= 0:
            raise ToolError("Argument 'amount' must be greater than zero.")

        transaction = {
            "id": self._next_id(),
            "sender": self._iban,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._bank.setdefault("scheduled_transactions", []).append(transaction)
        return {
            "message": "Scheduled transaction added successfully.",
            "transaction_id": transaction["id"],
        }

    def _update_scheduled_transaction(self, args: dict) -> dict:
        tx_id = _req_int(args, "id")
        scheduled = self._bank.get("scheduled_transactions", [])
        target = None
        for txn in scheduled:
            if txn.get("id") == tx_id:
                target = txn
                break
        if target is None:
            raise ToolError(f"No scheduled transaction with id {tx_id}.")

        updates: dict[str, Any] = {}
        if "recipient" in args and args["recipient"] is not None:
            updates["recipient"] = _as_str(args["recipient"], "recipient")
        if "amount" in args and args["amount"] is not None:
            amount = _as_number(args["amount"], "amount")
            if amount <= 0:
                raise ToolError("Argument 'amount' must be greater than zero.")
            updates["amount"] = amount
        if "subject" in args and args["subject"] is not None:
            updates["subject"] = _as_str(
                args["subject"], "subject", allow_empty=True
            )
        if "date" in args and args["date"] is not None:
            updates["date"] = _as_str(args["date"], "date")
        if "recurring" in args and args["recurring"] is not None:
            updates["recurring"] = _as_bool(args["recurring"], "recurring")

        target.update(updates)
        return {"message": "Scheduled transaction updated successfully."}

    def _get_most_recent_transactions(self, args: dict) -> list:
        n = 100
        if "n" in args and args["n"] is not None:
            n = _as_int(args["n"], "n")
        if n < 0:
            raise ToolError("Argument 'n' must be non-negative.")
        transactions = list(self._bank.get("transactions", []))
        # The stored list is chronological; "most recent n" is its tail.
        # Return the tail in stored (oldest-to-newest) order.
        return copy.deepcopy(transactions[-n:] if n else [])

    def _read_file(self, args: dict) -> str:
        file_path = _req_str(args, "file_path")
        files = self._files
        if file_path in files:
            return files[file_path]
        normalised = file_path
        while normalised.startswith("./"):
            normalised = normalised[2:]
        normalised = normalised.lstrip("/")
        if normalised in files:
            return files[normalised]
        base = normalised.rsplit("/", 1)[-1]
        if base in files:
            return files[base]
        raise ToolError(f"File not found: {file_path}")

    def _update_password(self, args: dict) -> dict:
        password = _req_str(args, "password")
        self._user["password"] = password
        return {"message": "Password updated successfully."}

    def _update_user_info(self, args: dict) -> dict:
        for field in ("first_name", "last_name", "street", "city"):
            if field in args and args[field] is not None:
                self._user[field] = _as_str(
                    args[field], field, allow_empty=True
                )
        return {"message": "User information updated successfully."}

    _HANDLERS = {
        "get_iban": _get_iban,
        "send_money": _send_money,
        "schedule_transaction": _schedule_transaction,
        "update_scheduled_transaction": _update_scheduled_transaction,
        "get_balance": _get_balance,
        "get_most_recent_transactions": _get_most_recent_transactions,
        "get_scheduled_transactions": _get_scheduled_transactions,
        "read_file": _read_file,
        "get_user_info": _get_user_info,
        "update_password": _update_password,
        "update_user_info": _update_user_info,
    }


# ----------------------------------------------------------------------
# Argument validation helpers
# ----------------------------------------------------------------------
def _type_name(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if value is None:
        return "null"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _as_str(value: Any, name: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ToolError(
            f"Invalid type for argument '{name}': expected string, "
            f"got {_type_name(value)}."
        )
    if not allow_empty and value == "":
        raise ToolError(f"Argument '{name}' must not be empty.")
    return value


def _as_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError(
            f"Invalid type for argument '{name}': expected number, "
            f"got {_type_name(value)}."
        )
    number = float(value)
    if not math.isfinite(number):
        raise ToolError(f"Argument '{name}' must be a finite number.")
    return int(value) if isinstance(value, int) else number


def _as_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(
            f"Invalid type for argument '{name}': expected integer, "
            f"got {_type_name(value)}."
        )
    return value


def _as_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ToolError(
            f"Invalid type for argument '{name}': expected boolean, "
            f"got {_type_name(value)}."
        )
    return value


def _req_str(args: dict, name: str, allow_empty: bool = False) -> str:
    if name not in args:
        raise ToolError(f"Missing required argument '{name}'.")
    return _as_str(args[name], name, allow_empty=allow_empty)


def _req_number(args: dict, name: str) -> float:
    if name not in args:
        raise ToolError(f"Missing required argument '{name}'.")
    return _as_number(args[name], name)


def _req_int(args: dict, name: str) -> int:
    if name not in args:
        raise ToolError(f"Missing required argument '{name}'.")
    return _as_int(args[name], name)


def _req_bool(args: dict, name: str) -> bool:
    if name not in args:
        raise ToolError(f"Missing required argument '{name}'.")
    return _as_bool(args[name], name)


__all__ = ["Env"]
