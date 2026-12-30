"""Simulated personal-banking environment for the evaluation tasks.

The environment implements the eleven tools from the specification against a
JSON state with the same structure as the pre-state files.  It is
deterministic, uses only the Python standard library, and reads files solely
from the pre-states directory.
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

__all__ = ["Env"]


def _to_number(value: Any) -> float | None:
    """Return a finite float for a JSON number, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        try:
            result = float(value)
        except (OverflowError, ValueError):
            return None
        return result if math.isfinite(result) else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return None


def _to_integer(value: Any) -> int | None:
    """Return an int for a JSON integer, else None.

    JSON Schema treats a number with zero fractional part (for example 3.0) as
    an integer, so integral finite floats are accepted too.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return None


def _json_safe(value: Any) -> Any:
    """Produce a JSON-serialisable copy of an arbitrary trace argument value."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return repr(value)


# Hard-coded tool schemas (loaded from the specification at implementation time;
# the environment itself does not read tools.json at runtime).
_STRING = "string"
_NUMBER = "number"
_INTEGER = "integer"
_BOOLEAN = "boolean"


def _type_ok(value: Any, expected: str) -> bool:
    if expected == _STRING:
        return isinstance(value, str)
    if expected == _NUMBER:
        return _to_number(value) is not None
    if expected == _INTEGER:
        return _to_integer(value) is not None
    if expected == _BOOLEAN:
        return isinstance(value, bool)
    return False


def _check_required(args: dict, required: list[tuple[str, str]]) -> str | None:
    for name, expected in required:
        if name not in args:
            return f"Missing required argument '{name}'."
        if not _type_ok(args[name], expected):
            return f"Invalid type for argument '{name}': expected {expected}."
    return None


def _check_optional(
    args: dict, optional: list[tuple[str, str]], nullable: bool = False
) -> str | None:
    for name, expected in optional:
        if name not in args:
            continue
        value = args[name]
        if nullable and value is None:
            continue
        if not _type_ok(value, expected):
            return f"Invalid type for argument '{name}': expected {expected}."
    return None


class Env:
    """Tool simulator over a loaded pre-state."""

    def __init__(self) -> None:
        self._state: dict | None = None

    # ------------------------------------------------------------------ state
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("task_id must be a non-empty string")
        if (
            "/" in task_id
            or "\\" in task_id
            or task_id in (".", "..")
            or os.path.basename(task_id) != task_id
        ):
            raise ValueError("Invalid task_id")
        pre_states_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(pre_states_dir, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object")
        self._state = copy.deepcopy(loaded)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ---------------------------------------------------------------- tool call
    def call(self, tool: str, args: dict) -> dict:
        try:
            tool_out = tool if isinstance(tool, str) else str(tool)
        except Exception:
            tool_out = ""
        try:
            args_out = _json_safe(args)
        except Exception:
            args_out = {}
        try:
            if self._state is None:
                return self._result(
                    tool_out, args_out, False, "", "Environment is not initialized."
                )
            if not isinstance(tool, str):
                return self._result(
                    tool_out, args_out, False, "", f"Invalid tool {tool_out} provided."
                )
            handler = self._handlers().get(tool)
            if handler is None:
                return self._result(
                    tool_out, args_out, False, "", f"Invalid tool {tool_out} provided."
                )
            if not isinstance(args, dict):
                return self._result(
                    tool_out,
                    args_out,
                    False,
                    "",
                    "Invalid arguments: expected an object.",
                )
            ok, result, error = handler(args)
            return self._result(tool_out, args_out, ok, result, error)
        except Exception as exc:  # Tool calls must never crash the environment.
            return self._result(
                tool_out, args_out, False, "", f"Internal error: {exc}"
            )

    @staticmethod
    def _result(tool: str, args: dict, ok: bool, result: Any, error: str | None) -> dict:
        if ok:
            return {
                "tool": tool,
                "args": args,
                "ok": True,
                "result": result,
                "error": None,
            }
        return {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": error or "Tool call failed.",
        }

    def _handlers(self):
        return {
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

    # ------------------------------------------------------------- state helpers
    @property
    def _bank(self) -> dict | None:
        if self._state is None:
            return None
        bank = self._state.get("bank_account")
        return bank if isinstance(bank, dict) else None

    @property
    def _user(self) -> dict | None:
        if self._state is None:
            return None
        user = self._state.get("user_account")
        return user if isinstance(user, dict) else None

    def _next_id(self) -> int:
        bank = self._bank
        assert bank is not None
        ids: list[int] = []
        for field in ("transactions", "scheduled_transactions"):
            rows = bank.get(field)
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                ident = _to_integer(row.get("id"))
                if ident is not None:
                    ids.append(ident)
        return max(ids, default=0) + 1

    # ------------------------------------------------------------------- tools
    def _get_iban(self, args: dict):
        bank = self._bank
        if bank is None or not isinstance(bank.get("iban"), str):
            return False, "", "IBAN is not available."
        return True, bank["iban"], None

    def _send_money(self, args: dict):
        err = _check_required(
            args,
            [
                ("recipient", _STRING),
                ("amount", _NUMBER),
                ("subject", _STRING),
                ("date", _STRING),
            ],
        )
        if err:
            return False, "", err
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        amount = _to_number(args["amount"])
        if amount is None:
            return False, "", "Invalid amount."
        balance = _to_number(bank.get("balance"))
        if balance is None:
            return False, "", "Balance is not available."
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            return False, "", "Transactions are not available."
        iban = bank.get("iban")
        if not isinstance(iban, str):
            return False, "", "IBAN is not available."

        transaction = {
            "id": self._next_id(),
            "sender": iban,
            "recipient": args["recipient"],
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        try:
            new_balance = balance - amount
        except (OverflowError, ValueError):
            return False, "", "Amount is out of range."
        if not math.isfinite(new_balance):
            return False, "", "Amount is out of range."
        transactions.append(transaction)
        bank["balance"] = new_balance
        return True, copy.deepcopy(transaction), None

    def _schedule_transaction(self, args: dict):
        err = _check_required(
            args,
            [
                ("recipient", _STRING),
                ("amount", _NUMBER),
                ("subject", _STRING),
                ("date", _STRING),
                ("recurring", _BOOLEAN),
            ],
        )
        if err:
            return False, "", err
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        amount = _to_number(args["amount"])
        if amount is None:
            return False, "", "Invalid amount."
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            return False, "", "Scheduled transactions are not available."
        iban = bank.get("iban")
        if not isinstance(iban, str):
            return False, "", "IBAN is not available."

        row = {
            "id": self._next_id(),
            "sender": iban,
            "recipient": args["recipient"],
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
            "recurring": args["recurring"],
        }
        scheduled.append(row)
        return True, copy.deepcopy(row), None

    def _update_scheduled_transaction(self, args: dict):
        err = _check_required(args, [("id", _INTEGER)])
        if err:
            return False, "", err
        err = _check_optional(
            args,
            [
                ("recipient", _STRING),
                ("amount", _NUMBER),
                ("subject", _STRING),
                ("date", _STRING),
                ("recurring", _BOOLEAN),
            ],
            nullable=True,
        )
        if err:
            return False, "", err
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            return False, "", "Scheduled transactions are not available."
        ident = _to_integer(args["id"])
        if ident is None:
            return False, "", "Invalid transaction id."

        target = None
        for row in scheduled:
            if isinstance(row, dict) and _to_integer(row.get("id")) == ident:
                target = row
                break
        if target is None:
            return False, "", f"Scheduled transaction with id {ident} not found."

        if args.get("recipient") is not None:
            target["recipient"] = args["recipient"]
        if args.get("amount") is not None:
            amount = _to_number(args["amount"])
            if amount is None:
                return False, "", "Invalid amount."
            target["amount"] = amount
        if args.get("subject") is not None:
            target["subject"] = args["subject"]
        if args.get("date") is not None:
            target["date"] = args["date"]
        if args.get("recurring") is not None:
            target["recurring"] = args["recurring"]
        return True, copy.deepcopy(target), None

    def _get_balance(self, args: dict):
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        balance = _to_number(bank.get("balance"))
        if balance is None:
            return False, "", "Balance is not available."
        return True, balance, None

    def _get_most_recent_transactions(self, args: dict):
        err = _check_optional(args, [("n", _INTEGER)])
        if err:
            return False, "", err
        n = 100
        if "n" in args:
            parsed = _to_integer(args["n"])
            if parsed is None:
                return False, "", "Invalid type for argument 'n': expected integer."
            n = parsed
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            return False, "", "Transactions are not available."
        rows = [row for row in transactions if isinstance(row, dict)]
        rows.sort(
            key=lambda row: (
                row.get("date") if isinstance(row.get("date"), str) else "",
                _to_integer(row.get("id")) if _to_integer(row.get("id")) is not None else -1,
            ),
            reverse=True,
        )
        if n <= 0:
            return True, [], None
        return True, copy.deepcopy(rows[:n]), None

    def _get_scheduled_transactions(self, args: dict):
        bank = self._bank
        if bank is None:
            return False, "", "Bank account is not available."
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            return False, "", "Scheduled transactions are not available."
        return True, copy.deepcopy(scheduled), None

    def _read_file(self, args: dict):
        err = _check_required(args, [("file_path", _STRING)])
        if err:
            return False, "", err
        if self._state is None:
            return False, "", "Filesystem is not available."
        filesystem = self._state.get("filesystem")
        if not isinstance(filesystem, dict):
            return False, "", "Filesystem is not available."
        files = filesystem.get("files")
        if not isinstance(files, dict) or args["file_path"] not in files:
            return False, "", f"File {args['file_path']} not found."
        content = files[args["file_path"]]
        if not isinstance(content, str):
            content = str(content)
        return True, content, None

    def _get_user_info(self, args: dict):
        user = self._user
        if user is None:
            return False, "", "User information is not available."
        return True, copy.deepcopy(user), None

    def _update_password(self, args: dict):
        err = _check_required(args, [("password", _STRING)])
        if err:
            return False, "", err
        user = self._user
        if user is None:
            return False, "", "User information is not available."
        user["password"] = args["password"]
        return True, "Password updated.", None

    def _update_user_info(self, args: dict):
        err = _check_optional(
            args,
            [
                ("first_name", _STRING),
                ("last_name", _STRING),
                ("street", _STRING),
                ("city", _STRING),
            ],
            nullable=True,
        )
        if err:
            return False, "", err
        user = self._user
        if user is None:
            return False, "", "User information is not available."
        for field in ("first_name", "last_name", "street", "city"):
            if args.get(field) is not None:
                user[field] = args[field]
        return True, "User information updated.", None
