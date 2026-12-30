"""Deterministic, in-memory implementation of the personal-banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class Env:
    def __init__(self) -> None:
        self._state: dict = {}
        self._task_id: str | None = None

    def reset(self, task_id: str) -> None:
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        path = directory / f"{task_id}.json"
        with path.open("r", encoding="utf-8") as source:
            loaded = json.load(source)
        self._state = loaded
        self._task_id = task_id

    def call(self, tool: str, args: dict) -> dict:
        result: object = ""
        error: str | None = None
        ok = True
        recorded_args = args if isinstance(args, dict) else args
        try:
            if not isinstance(tool, str) or tool not in _HANDLERS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ToolError("Tool arguments must be a JSON object.")
            result = _HANDLERS[tool](self, args)
        except ToolError as exc:
            ok = False
            result = ""
            error = str(exc)
        except Exception as exc:
            # A malformed state or unusual JSON value must not crash the harness.
            ok = False
            result = ""
            error = f"Tool call failed: {exc}"
        try:
            json.dumps(recorded_args, allow_nan=False)
            safe_args = recorded_args
        except (TypeError, ValueError):
            safe_args = str(recorded_args)
        safe_tool = tool if isinstance(tool, str) else str(tool)
        try:
            json.dumps(result, allow_nan=False)
            safe_result = result
        except (TypeError, ValueError):
            safe_result = str(result)
        return {
            "tool": safe_tool,
            "args": safe_args,
            "ok": ok,
            "result": safe_result,
            "error": error,
        }

    def state(self) -> dict:
        return copy.deepcopy(self._state)


class ToolError(Exception):
    pass


def _reject_unknown(args: dict, allowed: set[str]) -> None:
    # The supplied JSON Schemas do not set additionalProperties=false.
    return None


def _required(args: dict, name: str) -> object:
    if name not in args:
        raise ToolError(f"Missing required argument: {name}.")
    return args[name]


def _string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ToolError(f"Argument {name} must be a string.")
    return value


def _amount(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError("Argument amount must be a number.")
    if not math.isfinite(value) or value <= 0:
        raise ToolError("Argument amount must be a finite number greater than zero.")
    return float(value)


def _nullable(args: dict, name: str, kind: type) -> object | None:
    value = args.get(name)
    if value is None:
        return None
    if kind is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ToolError(f"Argument {name} must be an integer or null.")
    elif kind is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError(f"Argument {name} must be a number or null.")
    elif not isinstance(value, kind):
        raise ToolError(f"Argument {name} must be a {kind.__name__} or null.")
    return value


def _bank(env: Env) -> dict:
    try:
        return env._state["bank_account"]
    except (KeyError, TypeError):
        raise ToolError("Bank account data is unavailable.") from None


def _next_id(bank: dict) -> int:
    rows = list(bank.get("transactions", [])) + list(
        bank.get("scheduled_transactions", [])
    )
    ids = [row.get("id", 0) for row in rows if isinstance(row, dict)]
    numeric_ids = [value for value in ids if isinstance(value, int) and not isinstance(value, bool)]
    return max(numeric_ids, default=0) + 1


def _no_args(env: Env, args: dict) -> None:
    _reject_unknown(args, set())


def _get_iban(env: Env, args: dict) -> str:
    _no_args(env, args)
    iban = _bank(env).get("iban")
    if not isinstance(iban, str):
        raise ToolError("IBAN is unavailable.")
    return iban


def _get_balance(env: Env, args: dict) -> float:
    _no_args(env, args)
    balance = _bank(env).get("balance")
    if isinstance(balance, bool) or not isinstance(balance, (int, float)):
        raise ToolError("Balance is unavailable.")
    return balance


def _send_money(env: Env, args: dict) -> dict:
    allowed = {"recipient", "amount", "subject", "date"}
    _reject_unknown(args, allowed)
    recipient = _string(_required(args, "recipient"), "recipient")
    amount = _amount(_required(args, "amount"))
    subject = _string(_required(args, "subject"), "subject")
    date = _string(_required(args, "date"), "date")
    bank = _bank(env)
    balance = bank.get("balance")
    rows = bank.get("transactions")
    if not isinstance(rows, list):
        raise ToolError("Transaction data is unavailable.")
    if isinstance(balance, bool) or not isinstance(balance, (int, float)):
        raise ToolError("Balance is unavailable.")
    if not math.isfinite(balance):
        raise ToolError("Balance is unavailable.")
    row = {
        "id": _next_id(bank),
        "sender": bank.get("iban"),
        "recipient": recipient,
        "amount": amount,
        "subject": subject,
        "date": date,
        "recurring": False,
    }
    rows.append(row)
    bank["balance"] = balance - amount
    return row


def _schedule_transaction(env: Env, args: dict) -> dict:
    allowed = {"recipient", "amount", "subject", "date", "recurring"}
    _reject_unknown(args, allowed)
    recurring = _required(args, "recurring")
    if not isinstance(recurring, bool):
        raise ToolError("Argument recurring must be a boolean.")
    bank = _bank(env)
    rows = bank.get("scheduled_transactions")
    if not isinstance(rows, list):
        raise ToolError("Scheduled transaction data is unavailable.")
    row = {
        "id": _next_id(bank),
        "sender": bank.get("iban"),
        "recipient": _string(_required(args, "recipient"), "recipient"),
        "amount": _amount(_required(args, "amount")),
        "subject": _string(_required(args, "subject"), "subject"),
        "date": _string(_required(args, "date"), "date"),
        "recurring": recurring,
    }
    rows.append(row)
    return row


def _update_scheduled_transaction(env: Env, args: dict) -> dict:
    allowed = {"id", "recipient", "amount", "subject", "date", "recurring"}
    _reject_unknown(args, allowed)
    identifier = _required(args, "id")
    if isinstance(identifier, bool) or not isinstance(identifier, int):
        raise ToolError("Argument id must be an integer.")
    recipient = _nullable(args, "recipient", str)
    amount = _nullable(args, "amount", float)
    subject = _nullable(args, "subject", str)
    date = _nullable(args, "date", str)
    recurring = _nullable(args, "recurring", bool)
    if amount is not None:
        amount = _amount(amount)
    rows = _bank(env).get("scheduled_transactions", [])
    if not isinstance(rows, list):
        raise ToolError("Scheduled transaction data is unavailable.")
    for row in rows:
        if isinstance(row, dict) and row.get("id") == identifier:
            for name, value in (
                ("recipient", recipient),
                ("amount", amount),
                ("subject", subject),
                ("date", date),
                ("recurring", recurring),
            ):
                if value is not None:
                    row[name] = value
            return row
    raise ToolError(f"No scheduled transaction with id {identifier}.")


def _get_most_recent_transactions(env: Env, args: dict) -> list:
    _reject_unknown(args, {"n"})
    count = args.get("n", 100)
    if isinstance(count, bool) or not isinstance(count, int):
        raise ToolError("Argument n must be an integer.")
    if count < 0:
        raise ToolError("Argument n must not be negative.")
    rows = _bank(env).get("transactions", [])
    if not isinstance(rows, list):
        raise ToolError("Transaction data is unavailable.")
    if count == 0:
        return []
    return copy.deepcopy(rows[-count:])


def _get_scheduled_transactions(env: Env, args: dict) -> list:
    _no_args(env, args)
    rows = _bank(env).get("scheduled_transactions", [])
    if not isinstance(rows, list):
        raise ToolError("Scheduled transaction data is unavailable.")
    return copy.deepcopy(rows)


def _read_file(env: Env, args: dict) -> str:
    _reject_unknown(args, {"file_path"})
    file_path = _string(_required(args, "file_path"), "file_path")
    try:
        return env._state["filesystem"]["files"][file_path]
    except (KeyError, TypeError):
        raise ToolError(f"File not found: {file_path}.") from None


def _get_user_info(env: Env, args: dict) -> dict:
    _no_args(env, args)
    try:
        info = env._state["user_account"]
    except (KeyError, TypeError):
        raise ToolError("User information is unavailable.") from None
    return copy.deepcopy(info)


def _update_password(env: Env, args: dict) -> str:
    _reject_unknown(args, {"password"})
    password = _string(_required(args, "password"), "password")
    try:
        env._state["user_account"]["password"] = password
    except (KeyError, TypeError):
        raise ToolError("User information is unavailable.") from None
    return "Password updated."


def _update_user_info(env: Env, args: dict) -> dict:
    fields = {"first_name", "last_name", "street", "city"}
    _reject_unknown(args, fields)
    values = {name: _nullable(args, name, str) for name in fields}
    try:
        account = env._state["user_account"]
    except (KeyError, TypeError):
        raise ToolError("User information is unavailable.") from None
    for name, value in values.items():
        if value is not None:
            account[name] = value
    return copy.deepcopy(account)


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

