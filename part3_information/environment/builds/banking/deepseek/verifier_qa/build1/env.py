"""Deterministic simulated personal-banking environment for EDrift evaluation."""

from __future__ import annotations

import copy
import json
import math
import os
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class _ToolError(Exception):
    """Raised for a bad tool call (invalid arguments, missing data, ...)."""


def _is_int(value: Any) -> bool:
    """JSON-schema integer: integral number, booleans excluded."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value) and value.is_integer()
    return False


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def _is_str(value: Any) -> bool:
    return isinstance(value, str)


def _is_bool(value: Any) -> bool:
    return isinstance(value, bool)


def _decimal_subtract(left: Any, right: Any) -> float:
    try:
        return float(Decimal(str(left)) - Decimal(str(right)))
    except (InvalidOperation, ValueError, TypeError):
        return float(left) - float(right)


class Env:
    """In-memory personal-banking simulator backed by per-task pre-states."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self.pre_states_dir = (
            pre_states_dir
            if pre_states_dir is not None
            else os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        )
        self._state: Dict[str, Any] | None = None
        self._handlers: Dict[str, Callable[[Dict[str, Any]], Any]] = {
            "get_iban": self._get_iban,
            "send_money": self._send_money,
            "schedule_transaction": self._schedule_transaction,
            "update_scheduled_transaction": self._update_scheduled_transaction,
            "get_balance": self._get_balance,
            "get_most_recent_transactions": self._get_most_recent_transactions,
            "get_scheduled_transactions": self._get_scheduled_transactions,
            "read_file": self._read_file,
            "get_user_info": self._get_user_info,
            "update_password": self._update_password,
            "update_user_info": self._update_user_info,
        }

    # ------------------------------------------------------------------ public

    def reset(self, task_id: str) -> None:
        path = os.path.join(self.pre_states_dir, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        self._state = copy.deepcopy(data)
        return None

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if self._state is None:
                response["error"] = "Environment has not been reset."
                return response
            if not isinstance(tool, str) or tool not in self._handlers:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "Arguments must be a JSON object."
                return response
            result = self._handlers[tool](args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
            return response
        except _ToolError as exc:
            response["error"] = str(exc)
            return response
        except Exception as exc:  # never crash the harness
            response["error"] = f"Internal error: {exc}"
            return response

    # ---------------------------------------------------------------- helpers

    def _bank(self) -> Dict[str, Any]:
        assert self._state is not None
        return self._state["bank_account"]

    def _files(self) -> Dict[str, str]:
        assert self._state is not None
        return self._state["filesystem"]["files"]

    def _user(self) -> Dict[str, Any]:
        assert self._state is not None
        return self._state["user_account"]

    @staticmethod
    def _require(args: Dict[str, Any], field: str, check: Callable[[Any], bool],
                 label: str) -> Any:
        if field not in args:
            raise _ToolError(f"Missing required property '{field}'.")
        value = args[field]
        if not check(value):
            raise _ToolError(f"Invalid value for '{field}': expected {label}.")
        return value

    def _next_id(self) -> int:
        bank = self._bank()
        ids = [
            row.get("id")
            for key in ("transactions", "scheduled_transactions")
            for row in bank.get(key, [])
            if isinstance(row, dict) and _is_int(row.get("id"))
        ]
        return (max(int(value) for value in ids) + 1) if ids else 1

    # ------------------------------------------------------------------ tools

    def _get_iban(self, args: Dict[str, Any]) -> str:
        return str(self._bank().get("iban", ""))

    def _get_balance(self, args: Dict[str, Any]) -> float:
        return float(self._bank().get("balance", 0.0))

    def _get_user_info(self, args: Dict[str, Any]) -> dict:
        return copy.deepcopy(self._user())

    def _get_most_recent_transactions(self, args: Dict[str, Any]) -> list:
        if "n" in args:
            n_raw = args["n"]
            if not _is_int(n_raw):
                raise _ToolError("Invalid value for 'n': expected integer.")
            n = int(n_raw)
        else:
            n = 100
        if n < 0:
            raise _ToolError("Invalid value for 'n': must be non-negative.")
        transactions = self._bank().get("transactions", [])
        if n == 0:
            return []
        return copy.deepcopy(transactions[-n:])

    def _get_scheduled_transactions(self, args: Dict[str, Any]) -> list:
        return copy.deepcopy(self._bank().get("scheduled_transactions", []))

    def _read_file(self, args: Dict[str, Any]) -> str:
        file_path = self._require(args, "file_path", _is_str, "string")
        files = self._files()
        if file_path not in files:
            raise _ToolError(f"File not found: {file_path}")
        return str(files[file_path])

    def _send_money(self, args: Dict[str, Any]) -> dict:
        recipient = self._require(args, "recipient", _is_str, "string")
        amount = self._require(args, "amount", _is_number, "number")
        subject = self._require(args, "subject", _is_str, "string")
        date = self._require(args, "date", _is_str, "string")
        if float(amount) <= 0.0:
            raise _ToolError("Invalid value for 'amount': must be positive.")
        bank = self._bank()
        transaction = {
            "id": self._next_id(),
            "sender": bank.get("iban"),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        bank.setdefault("transactions", []).append(transaction)
        bank["balance"] = _decimal_subtract(bank.get("balance", 0.0), amount)
        return copy.deepcopy(transaction)

    def _schedule_transaction(self, args: Dict[str, Any]) -> dict:
        recipient = self._require(args, "recipient", _is_str, "string")
        amount = self._require(args, "amount", _is_number, "number")
        subject = self._require(args, "subject", _is_str, "string")
        date = self._require(args, "date", _is_str, "string")
        recurring = self._require(args, "recurring", _is_bool, "boolean")
        if float(amount) <= 0.0:
            raise _ToolError("Invalid value for 'amount': must be positive.")
        bank = self._bank()
        scheduled = {
            "id": self._next_id(),
            "sender": bank.get("iban"),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        bank.setdefault("scheduled_transactions", []).append(scheduled)
        return copy.deepcopy(scheduled)

    def _update_scheduled_transaction(self, args: Dict[str, Any]) -> dict:
        id_raw = self._require(args, "id", _is_int, "integer")
        if "recipient" in args and args["recipient"] is not None:
            recipient = args["recipient"]
            if not _is_str(recipient):
                raise _ToolError("Invalid value for 'recipient': expected string or null.")
        else:
            recipient = None
        if "amount" in args and args["amount"] is not None:
            amount = args["amount"]
            if not _is_number(amount):
                raise _ToolError("Invalid value for 'amount': expected number or null.")
            if float(amount) <= 0.0:
                raise _ToolError("Invalid value for 'amount': must be positive.")
        else:
            amount = None
        if "subject" in args and args["subject"] is not None:
            subject = args["subject"]
            if not _is_str(subject):
                raise _ToolError("Invalid value for 'subject': expected string or null.")
        else:
            subject = None
        if "date" in args and args["date"] is not None:
            date = args["date"]
            if not _is_str(date):
                raise _ToolError("Invalid value for 'date': expected string or null.")
        else:
            date = None
        if "recurring" in args and args["recurring"] is not None:
            recurring = args["recurring"]
            if not _is_bool(recurring):
                raise _ToolError("Invalid value for 'recurring': expected boolean or null.")
        else:
            recurring = None

        target_id = int(id_raw)
        bank = self._bank()
        match = None
        for row in bank.get("scheduled_transactions", []):
            if isinstance(row, dict) and row.get("id") == target_id:
                match = row
                break
        if match is None:
            raise _ToolError(f"Scheduled transaction with id {target_id} not found.")
        if recipient is not None:
            match["recipient"] = recipient
        if amount is not None:
            match["amount"] = float(amount)
        if subject is not None:
            match["subject"] = subject
        if date is not None:
            match["date"] = date
        if recurring is not None:
            match["recurring"] = recurring
        return copy.deepcopy(match)

    def _update_password(self, args: Dict[str, Any]) -> dict:
        password = self._require(args, "password", _is_str, "string")
        self._user()["password"] = password
        return {"message": "Password updated."}

    def _update_user_info(self, args: Dict[str, Any]) -> dict:
        user = self._user()
        updates: Dict[str, str] = {}
        for arg_name in ("first_name", "last_name", "street", "city"):
            if arg_name in args:
                value = args[arg_name]
                if value is None:
                    continue
                if not _is_str(value):
                    raise _ToolError(
                        f"Invalid value for '{arg_name}': expected string or null."
                    )
                updates[arg_name] = value
        for arg_name, value in updates.items():
            user[arg_name] = value
        return copy.deepcopy(user)
