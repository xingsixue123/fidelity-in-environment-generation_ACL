"""Simulated personal-banking backend environment.

Implements the 11 tools defined in the task specification against a JSON
environment state (bank account, transactions, scheduled transactions,
filesystem, and user account).  Only the Python standard library is used.
"""

from __future__ import annotations

import copy
import json
import math
import os
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_EMPTY_STATE: dict[str, Any] = {
    "bank_account": {
        "balance": 0.0,
        "iban": "",
        "transactions": [],
        "scheduled_transactions": [],
    },
    "filesystem": {"files": {}},
    "user_account": {
        "first_name": "",
        "last_name": "",
        "street": "",
        "city": "",
        "password": "",
    },
}

_TOOL_NAMES = {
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


class _ArgError(Exception):
    """Raised for invalid tool arguments."""


def _echo_args(args: Any) -> Any:
    """Return a JSON-safe copy of args for inclusion in the trace entry."""
    try:
        json.dumps(args)
        return copy.deepcopy(args)
    except Exception:
        return str(args)


def _require_str(args: dict[str, Any], name: str) -> str:
    if name not in args:
        raise _ArgError(f"Missing required argument '{name}'.")
    value = args[name]
    if not isinstance(value, str):
        raise _ArgError(f"Argument '{name}' must be a string.")
    return value


def _coerce_number(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise _ArgError(f"Argument '{name}' must be a number.")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise _ArgError(f"Argument '{name}' must be a number.")
        try:
            number = float(text)
        except ValueError as exc:
            raise _ArgError(f"Argument '{name}' must be a number.") from exc
    else:
        raise _ArgError(f"Argument '{name}' must be a number.")
    if not math.isfinite(number):
        raise _ArgError(f"Argument '{name}' must be a finite number.")
    return number


def _coerce_int(value: Any, name: str) -> int:
    if isinstance(value, bool):
        raise _ArgError(f"Argument '{name}' must be an integer.")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise _ArgError(f"Argument '{name}' must be an integer.")
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            try:
                number = float(text)
                if math.isfinite(number) and number.is_integer():
                    return int(number)
            except ValueError:
                pass
        raise _ArgError(f"Argument '{name}' must be an integer.")
    raise _ArgError(f"Argument '{name}' must be an integer.")


def _require_bool(args: dict[str, Any], name: str) -> bool:
    if name not in args:
        raise _ArgError(f"Missing required argument '{name}'.")
    value = args[name]
    if not isinstance(value, bool):
        raise _ArgError(f"Argument '{name}' must be a boolean.")
    return value


def _optional_nullable_str(args: dict[str, Any], name: str) -> str | None:
    if name not in args or args[name] is None:
        return None
    value = args[name]
    if not isinstance(value, str):
        raise _ArgError(f"Argument '{name}' must be a string or null.")
    return value


def _optional_nullable_number(args: dict[str, Any], name: str) -> float | None:
    if name not in args or args[name] is None:
        return None
    return _coerce_number(args[name], name)


def _optional_nullable_bool(args: dict[str, Any], name: str) -> bool | None:
    if name not in args or args[name] is None:
        return None
    value = args[name]
    if not isinstance(value, bool):
        raise _ArgError(f"Argument '{name}' must be a boolean or null.")
    return value


class Env:
    """In-memory simulator for the personal-banking task environment."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._explicit_pre_states_dir = pre_states_dir
        self._state: dict[str, Any] | None = None

    # ------------------------------------------------------------------ setup
    def _pre_states_dir(self) -> str:
        return (
            self._explicit_pre_states_dir
            or os.environ.get("EDRIFT_PRE_STATES")
            or DEFAULT_PRE_STATES
        )

    def reset(self, task_id: str) -> None:
        path = os.path.join(self._pre_states_dir(), f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        self._state = copy.deepcopy(data)

    def state(self) -> dict[str, Any]:
        if self._state is None:
            return copy.deepcopy(_EMPTY_STATE)
        return copy.deepcopy(self._state)

    # ---------------------------------------------------------------- dispatch
    def call(self, tool: str, args: dict | None = None) -> dict:
        tool_label = tool if isinstance(tool, str) else str(tool)
        args_echo = _echo_args(args)
        try:
            if not isinstance(tool, str) or tool not in _TOOL_NAMES:
                return {
                    "tool": tool_label,
                    "args": args_echo,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool_label} provided.",
                }
            if args is None:
                arg_dict: dict[str, Any] = {}
                args_echo = {}
            elif isinstance(args, dict):
                arg_dict = args
            else:
                return {
                    "tool": tool,
                    "args": args_echo,
                    "ok": False,
                    "result": "",
                    "error": "Arguments must be a JSON object.",
                }
            if self._state is None:
                return {
                    "tool": tool,
                    "args": args_echo,
                    "ok": False,
                    "result": "",
                    "error": "No environment state loaded. Call reset(task_id) first.",
                }
            handler = getattr(self, f"_tool_{tool}")
            return handler(tool, arg_dict, args_echo)
        except Exception as exc:  # defensive: call must never crash
            return {
                "tool": tool_label,
                "args": args_echo,
                "ok": False,
                "result": "",
                "error": f"Unexpected error: {exc}",
            }

    # --------------------------------------------------------------- internals
    def _ok(self, tool: str, args: Any, result: Any) -> dict:
        return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}

    def _err(self, tool: str, args: Any, message: str) -> dict:
        return {"tool": tool, "args": args, "ok": False, "result": "", "error": message}

    def _bank(self) -> dict[str, Any]:
        assert self._state is not None
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise _ArgError("Bank account data is unavailable.")
        return bank

    def _user(self) -> dict[str, Any]:
        assert self._state is not None
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ArgError("User account data is unavailable.")
        return user

    def _next_id(self) -> int:
        bank = self._bank()
        ids: list[int] = []
        for key in ("transactions", "scheduled_transactions"):
            items = bank.get(key)
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        item_id = item.get("id")
                        if isinstance(item_id, int) and not isinstance(item_id, bool):
                            ids.append(item_id)
        return max(ids) + 1 if ids else 1

    # ------------------------------------------------------------------ tools
    def _tool_get_iban(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        iban = bank.get("iban")
        if not isinstance(iban, str):
            return self._err(tool, echo, "Account IBAN is unavailable.")
        return self._ok(tool, echo, iban)

    def _tool_get_balance(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        balance = bank.get("balance")
        if isinstance(balance, bool) or not isinstance(balance, (int, float)):
            return self._err(tool, echo, "Account balance is unavailable.")
        return self._ok(tool, echo, balance)

    def _tool_send_money(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            recipient = _require_str(args, "recipient")
            if "amount" not in args:
                raise _ArgError("Missing required argument 'amount'.")
            amount = _coerce_number(args.get("amount"), "amount")
            subject = _require_str(args, "subject")
            date = _require_str(args, "date")
            if amount <= 0:
                raise _ArgError("Argument 'amount' must be positive.")
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            transactions = []
            bank["transactions"] = transactions
        transaction = {
            "id": self._next_id(),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        transactions.append(transaction)
        return self._ok(tool, echo, copy.deepcopy(transaction))

    def _tool_schedule_transaction(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            recipient = _require_str(args, "recipient")
            if "amount" not in args:
                raise _ArgError("Missing required argument 'amount'.")
            amount = _coerce_number(args.get("amount"), "amount")
            subject = _require_str(args, "subject")
            date = _require_str(args, "date")
            recurring = _require_bool(args, "recurring")
            if amount <= 0:
                raise _ArgError("Argument 'amount' must be positive.")
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            scheduled = []
            bank["scheduled_transactions"] = scheduled
        transaction = {
            "id": self._next_id(),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        scheduled.append(transaction)
        return self._ok(tool, echo, copy.deepcopy(transaction))

    def _tool_update_scheduled_transaction(
        self, tool: str, args: dict, echo: Any
    ) -> dict:
        try:
            if "id" not in args:
                raise _ArgError("Missing required argument 'id'.")
            transaction_id = _coerce_int(args.get("id"), "id")
            updates: dict[str, Any] = {}
            recipient = _optional_nullable_str(args, "recipient")
            if recipient is not None:
                updates["recipient"] = recipient
            amount = _optional_nullable_number(args, "amount")
            if amount is not None:
                if amount <= 0:
                    raise _ArgError("Argument 'amount' must be positive.")
                updates["amount"] = amount
            subject = _optional_nullable_str(args, "subject")
            if subject is not None:
                updates["subject"] = subject
            date = _optional_nullable_str(args, "date")
            if date is not None:
                updates["date"] = date
            recurring = _optional_nullable_bool(args, "recurring")
            if recurring is not None:
                updates["recurring"] = recurring
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            return self._err(tool, echo, "No scheduled transactions are available.")
        target = None
        for item in scheduled:
            if isinstance(item, dict) and item.get("id") == transaction_id:
                target = item
                break
        if target is None:
            return self._err(
                tool,
                echo,
                f"Scheduled transaction with id {transaction_id} was not found.",
            )
        target.update(updates)
        return self._ok(tool, echo, copy.deepcopy(target))

    def _tool_get_most_recent_transactions(
        self, tool: str, args: dict, echo: Any
    ) -> dict:
        try:
            if "n" in args:
                if args["n"] is None:
                    raise _ArgError("Argument 'n' must be an integer.")
                n = _coerce_int(args["n"], "n")
            else:
                n = 100
            if n < 0:
                raise _ArgError("Argument 'n' must be non-negative.")
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            transactions = []
        if n == 0:
            result: list[Any] = []
        else:
            result = [copy.deepcopy(t) for t in transactions[-n:]]
        return self._ok(tool, echo, result)

    def _tool_get_scheduled_transactions(
        self, tool: str, args: dict, echo: Any
    ) -> dict:
        try:
            bank = self._bank()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            scheduled = []
        return self._ok(tool, echo, [copy.deepcopy(t) for t in scheduled])

    def _tool_read_file(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            file_path = _require_str(args, "file_path")
            if self._state is None:
                raise _ArgError("No environment state loaded.")
            filesystem = self._state.get("filesystem")
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        if not isinstance(filesystem, dict):
            return self._err(tool, echo, "Filesystem data is unavailable.")
        files = filesystem.get("files")
        if not isinstance(files, dict):
            return self._err(tool, echo, "Filesystem data is unavailable.")
        if file_path not in files:
            return self._err(tool, echo, f"File '{file_path}' was not found.")
        content = files[file_path]
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        return self._ok(tool, echo, content)

    def _tool_get_user_info(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            user = self._user()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        return self._ok(tool, echo, copy.deepcopy(user))

    def _tool_update_password(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            password = _require_str(args, "password")
            user = self._user()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        user["password"] = password
        return self._ok(tool, echo, "Password updated successfully.")

    def _tool_update_user_info(self, tool: str, args: dict, echo: Any) -> dict:
        try:
            updates: dict[str, str] = {}
            for field in ("first_name", "last_name", "street", "city"):
                value = _optional_nullable_str(args, field)
                if value is not None:
                    updates[field] = value
            user = self._user()
        except _ArgError as exc:
            return self._err(tool, echo, str(exc))
        user.update(updates)
        return self._ok(tool, echo, copy.deepcopy(user))
