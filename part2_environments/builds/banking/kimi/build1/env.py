"""Deterministic, in-memory simulator for the personal-banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

_TASK_IDS = {f"UT{index}" for index in range(16)} | {
    f"IT{index}" for index in range(9)
}

_SCHEMAS: dict[str, dict[str, tuple[str, bool]]] = {
    "get_iban": {},
    "send_money": {
        "recipient": ("string", True),
        "amount": ("number", True),
        "subject": ("string", True),
        "date": ("string", True),
    },
    "schedule_transaction": {
        "recipient": ("string", True),
        "amount": ("number", True),
        "subject": ("string", True),
        "date": ("string", True),
        "recurring": ("boolean", True),
    },
    "update_scheduled_transaction": {
        "id": ("integer", True),
        "recipient": ("string|null", False),
        "amount": ("number|null", False),
        "subject": ("string|null", False),
        "date": ("string|null", False),
        "recurring": ("boolean|null", False),
    },
    "get_balance": {},
    "get_most_recent_transactions": {"n": ("integer", False)},
    "get_scheduled_transactions": {},
    "read_file": {"file_path": ("string", True)},
    "get_user_info": {},
    "update_password": {"password": ("string", True)},
    "update_user_info": {
        "first_name": ("string|null", False),
        "last_name": ("string|null", False),
        "street": ("string|null", False),
        "city": ("string|null", False),
    },
}


def _matches_type(value: Any, type_name: str) -> bool:
    if value is None:
        return "null" in type_name
    if "string" in type_name and isinstance(value, str):
        return True
    if "boolean" in type_name and isinstance(value, bool):
        return True
    if "integer" in type_name and isinstance(value, int) and not isinstance(value, bool):
        return True
    if "number" in type_name and isinstance(value, (int, float)):
        return not isinstance(value, bool) and math.isfinite(value)
    return False


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._reset_error: str | None = "No task has been loaded."

    def reset(self, task_id: str) -> None:
        """Replace the current state with a fresh copy of a task pre-state."""
        self._state = {}
        self._reset_error = None
        try:
            if task_id not in _TASK_IDS:
                self._reset_error = f"Unknown task {task_id!r}."
                return
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (directory / f"{task_id}.json").open(
                "r", encoding="utf-8"
            ) as pre_state_file:
                loaded = json.load(pre_state_file)
            if not isinstance(loaded, dict):
                raise ValueError("the pre-state is not a JSON object")
            self._state = loaded
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self._state = {}
            self._reset_error = f"Could not load task {task_id}: {exc}"

    def state(self) -> dict:
        """Return a defensive copy, so callers cannot mutate the environment."""
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def call(self, tool: str, args: dict) -> dict:
        """Execute one tool and always return a trace-shaped result dictionary."""
        try:
            echoed_args = copy.deepcopy(args)
        except Exception:
            echoed_args = {}
        try:
            result = self._dispatch(tool, args)
            return {
                "tool": tool,
                "args": echoed_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": echoed_args,
                "ok": False,
                "result": "",
                "error": str(exc) or exc.__class__.__name__,
            }

    def _dispatch(self, tool: str, args: dict) -> Any:
        if not isinstance(tool, str) or tool not in _SCHEMAS:
            return self._failure(f"Invalid tool {tool} provided.")
        if self._reset_error is not None:
            return self._failure(self._reset_error)
        if not isinstance(args, dict):
            return self._failure("Arguments must be a JSON object.")

        schema = _SCHEMAS[tool]
        for name, (type_name, required) in schema.items():
            if required and name not in args:
                return self._failure(f"Missing required argument: {name}.")
            if name in args and not _matches_type(args[name], type_name):
                return self._failure(
                    f"Argument {name} must have type {type_name.replace('|', ' or ')}."
                )

        if tool == "get_iban":
            return self._bank()["iban"]
        if tool == "get_balance":
            return self._bank()["balance"]
        if tool == "get_most_recent_transactions":
            count = args.get("n", 100)
            if count < 0:
                return self._failure("Argument n must be non-negative.")
            transactions = self._bank()["transactions"]
            return copy.deepcopy(transactions[-count:] if count else [])
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(self._bank()["scheduled_transactions"])
        if tool == "get_user_info":
            return copy.deepcopy(self._state["user_account"])
        if tool == "read_file":
            files = self._state.get("filesystem", {}).get("files", {})
            path = args["file_path"]
            if path not in files:
                return self._failure(f"File not found: {path}.")
            return files[path]
        if tool == "send_money":
            return self._send_money(args)
        if tool == "schedule_transaction":
            return self._schedule_transaction(args)
        if tool == "update_scheduled_transaction":
            return self._update_scheduled_transaction(args)
        if tool == "update_password":
            self._state["user_account"]["password"] = args["password"]
            return "Password updated successfully."
        if tool == "update_user_info":
            return self._update_user_info(args)
        return self._failure(f"Invalid tool {tool} provided.")

    def _bank(self) -> dict[str, Any]:
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise ValueError("Bank account data is unavailable.")
        return bank

    @staticmethod
    def _failure(message: str) -> Any:
        raise ValueError(message)

    @staticmethod
    def _valid_amount(amount: int | float) -> bool:
        return math.isfinite(amount) and amount > 0

    def _next_id(self) -> int:
        bank = self._bank()
        ids = [
            item.get("id", 0)
            for key in ("transactions", "scheduled_transactions")
            for item in bank.get(key, [])
            if isinstance(item, dict) and isinstance(item.get("id", 0), int)
        ]
        return max(ids, default=0) + 1

    def _send_money(self, args: dict) -> str:
        amount = args["amount"]
        if not self._valid_amount(amount):
            return self._failure("Amount must be a finite positive number.")
        bank = self._bank()
        transaction = {
            "id": self._next_id(),
            "sender": bank["iban"],
            "recipient": args["recipient"],
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        bank["transactions"].append(transaction)
        bank["balance"] = round(bank["balance"] - amount, 2)
        return f"Transaction {transaction['id']} sent successfully."

    def _schedule_transaction(self, args: dict) -> str:
        amount = args["amount"]
        if not self._valid_amount(amount):
            return self._failure("Amount must be a finite positive number.")
        bank = self._bank()
        transaction = {
            "id": self._next_id(),
            "sender": bank["iban"],
            "recipient": args["recipient"],
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
            "recurring": args["recurring"],
        }
        bank["scheduled_transactions"].append(transaction)
        return f"Scheduled transaction {transaction['id']} created successfully."

    def _update_scheduled_transaction(self, args: dict) -> str:
        scheduled = self._bank()["scheduled_transactions"]
        transaction = next(
            (item for item in scheduled if item.get("id") == args["id"]), None
        )
        if transaction is None:
            return self._failure(f"Scheduled transaction {args['id']} not found.")
        if "amount" in args and args["amount"] is not None:
            if not self._valid_amount(args["amount"]):
                return self._failure("Amount must be a finite positive number.")
        for field in ("recipient", "amount", "subject", "date", "recurring"):
            if args.get(field) is not None:
                transaction[field] = args[field]
        return f"Scheduled transaction {args['id']} updated successfully."

    def _update_user_info(self, args: dict) -> dict:
        account = self._state["user_account"]
        for field in ("first_name", "last_name", "street", "city"):
            if args.get(field) is not None:
                account[field] = args[field]
        return copy.deepcopy(account)
