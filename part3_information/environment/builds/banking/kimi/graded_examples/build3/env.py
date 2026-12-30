"""Deterministic, in-memory implementation of the banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


def _empty_state() -> dict[str, Any]:
    return {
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


class Env:
    def __init__(self) -> None:
        self._state = _empty_state()

    def reset(self, task_id: str) -> None:
        self._state = _empty_state()
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            return
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        try:
            with (root / f"{task_id}.json").open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._state = loaded
        except (OSError, ValueError, TypeError):
            return

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _HANDLERS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "Tool arguments must be an object."
                return response
            result = _HANDLERS[tool](self, args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except _ToolError as exc:
            response["error"] = str(exc)
        except Exception as exc:
            response["error"] = f"Tool error: {exc}"
        return response

    def _bank(self) -> dict[str, Any]:
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise _ToolError("Bank account data is unavailable.")
        return bank

    def _user(self) -> dict[str, Any]:
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("User account data is unavailable.")
        return user

    def _next_id(self) -> int:
        bank = self._bank()
        records = bank.get("transactions", []) + bank.get("scheduled_transactions", [])
        ids = [record.get("id", 0) for record in records if isinstance(record, dict)]
        numeric_ids = [value for value in ids if type(value) is int]
        return max(numeric_ids, default=0) + 1


class _ToolError(Exception):
    pass


def _required(args: dict, name: str) -> Any:
    if name not in args:
        raise _ToolError(f"Missing required argument: {name}.")
    return args[name]


def _string(value: Any, name: str) -> str:
    if type(value) is not str:
        raise _ToolError(f"Argument {name} must be a string.")
    return value


def _integer(value: Any, name: str) -> int:
    if type(value) is not int:
        raise _ToolError(f"Argument {name} must be an integer.")
    return value


def _boolean(value: Any, name: str) -> bool:
    if type(value) is not bool:
        raise _ToolError(f"Argument {name} must be a boolean.")
    return value


def _number(value: Any, name: str) -> float:
    if type(value) not in (int, float):
        raise _ToolError(f"Argument {name} must be a number.")
    try:
        converted = float(value)
    except (OverflowError, ValueError) as exc:
        raise _ToolError(f"Argument {name} must be a finite number.") from exc
    if not math.isfinite(converted):
        raise _ToolError(f"Argument {name} must be a finite number.")
    return converted


def _get_iban(env: Env, args: dict) -> str:
    iban = env._bank().get("iban")
    if type(iban) is not str:
        raise _ToolError("IBAN is unavailable.")
    return iban


def _get_balance(env: Env, args: dict) -> float:
    balance = env._bank().get("balance")
    if type(balance) not in (int, float) or not math.isfinite(balance):
        raise _ToolError("Balance is unavailable.")
    return balance


def _transaction_arguments(args: dict) -> tuple[str, float, str, str]:
    return (
        _string(_required(args, "recipient"), "recipient"),
        _number(_required(args, "amount"), "amount"),
        _string(_required(args, "subject"), "subject"),
        _string(_required(args, "date"), "date"),
    )


def _send_money(env: Env, args: dict) -> dict[str, str]:
    recipient, amount, subject, date = _transaction_arguments(args)
    bank = env._bank()
    transactions = bank.get("transactions")
    if not isinstance(transactions, list):
        raise _ToolError("Transaction data is unavailable.")
    transaction = {
        "id": env._next_id(),
        "sender": _get_iban(env, {}),
        "recipient": recipient,
        "amount": amount,
        "subject": subject,
        "date": date,
        "recurring": False,
    }
    transactions.append(transaction)
    return {"message": f"Transaction to {recipient} for {amount} sent."}


def _schedule_transaction(env: Env, args: dict) -> dict[str, str]:
    recipient, amount, subject, date = _transaction_arguments(args)
    recurring = _boolean(_required(args, "recurring"), "recurring")
    bank = env._bank()
    scheduled = bank.get("scheduled_transactions")
    if not isinstance(scheduled, list):
        raise _ToolError("Scheduled transaction data is unavailable.")
    scheduled.append(
        {
            "id": env._next_id(),
            "sender": _get_iban(env, {}),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
    )
    return {"message": f"Transaction to {recipient} for {amount} scheduled."}


def _update_scheduled_transaction(env: Env, args: dict) -> dict[str, str]:
    transaction_id = _integer(_required(args, "id"), "id")
    scheduled = env._bank().get("scheduled_transactions")
    if not isinstance(scheduled, list):
        raise _ToolError("Scheduled transaction data is unavailable.")
    transaction = next(
        (
            record
            for record in scheduled
            if isinstance(record, dict) and record.get("id") == transaction_id
        ),
        None,
    )
    if transaction is None:
        raise _ToolError(f"No scheduled transaction with ID {transaction_id} exists.")
    for name in ("recipient", "subject", "date"):
        if args.get(name) is not None:
            transaction[name] = _string(args[name], name)
    if args.get("amount") is not None:
        transaction["amount"] = _number(args["amount"], "amount")
    if args.get("recurring") is not None:
        transaction["recurring"] = _boolean(args["recurring"], "recurring")
    return {"message": f"Transaction with ID {transaction_id} updated."}


def _get_most_recent_transactions(env: Env, args: dict) -> list:
    count = _integer(args.get("n", 100), "n")
    if count < 0:
        raise _ToolError("Argument n must be non-negative.")
    transactions = env._bank().get("transactions")
    if not isinstance(transactions, list):
        raise _ToolError("Transaction data is unavailable.")
    if count == 0:
        return []
    return copy.deepcopy(transactions[-count:])


def _get_scheduled_transactions(env: Env, args: dict) -> list:
    scheduled = env._bank().get("scheduled_transactions")
    if not isinstance(scheduled, list):
        raise _ToolError("Scheduled transaction data is unavailable.")
    return copy.deepcopy(scheduled)


def _read_file(env: Env, args: dict) -> str:
    file_path = _string(_required(args, "file_path"), "file_path")
    filesystem = env._state.get("filesystem")
    files = filesystem.get("files") if isinstance(filesystem, dict) else None
    if not isinstance(files, dict):
        raise _ToolError("Filesystem data is unavailable.")
    contents = files.get(file_path, "")
    if type(contents) is not str:
        raise _ToolError(f"File {file_path} is unavailable.")
    return contents


def _public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        name: copy.deepcopy(user.get(name, ""))
        for name in ("first_name", "last_name", "street", "city")
    }


def _get_user_info(env: Env, args: dict) -> dict:
    return _public_user(env._user())


def _update_password(env: Env, args: dict) -> dict[str, str]:
    password = _string(_required(args, "password"), "password")
    env._user()["password"] = password
    return {"message": "Password updated."}


def _update_user_info(env: Env, args: dict) -> dict:
    user = env._user()
    for name in ("first_name", "last_name", "street", "city"):
        if args.get(name) is not None:
            user[name] = _string(args[name], name)
    return _public_user(user)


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
