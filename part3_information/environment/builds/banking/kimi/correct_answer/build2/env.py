"""Deterministic, in-memory implementation of the personal-banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("task_id must be a non-empty string")
        if Path(task_id).name != task_id or task_id in {".", ".."}:
            raise ValueError("Invalid task_id")
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (root / f"{task_id}.json").open("r", encoding="utf-8") as source:
            loaded = json.load(source)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object")
        self._state = loaded

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        result: Any = ""
        error: str | None = None
        try:
            if self._state is None:
                raise ValueError("Environment has not been reset.")
            if not isinstance(tool, str) or tool not in _TOOLS:
                name = tool if isinstance(tool, str) else repr(tool)
                raise ValueError(f"Invalid tool {name} provided.")
            checked = _validate(tool, args)
            result = getattr(self, f"_do_{tool}")(**checked)
            json.dumps(result, allow_nan=False)
        except Exception as exc:
            result = ""
            error = str(exc) or exc.__class__.__name__
        return {
            "tool": tool,
            "args": args,
            "ok": error is None,
            "result": result,
            "error": error,
        }

    @property
    def _bank(self) -> dict[str, Any]:
        assert self._state is not None
        return self._state["bank_account"]

    def _do_get_iban(self) -> str:
        return self._bank["iban"]

    def _do_get_balance(self) -> float | int:
        return self._bank["balance"]

    def _do_get_most_recent_transactions(self, n: int = 100) -> list:
        transactions = self._bank["transactions"]
        return copy.deepcopy(transactions[-n:] if n else [])

    def _do_get_scheduled_transactions(self) -> list:
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _do_read_file(self, file_path: str) -> str:
        files = self._state["filesystem"]["files"]  # type: ignore[index]
        if file_path not in files:
            raise ValueError(f"File {file_path} not found.")
        return files[file_path]

    def _do_get_user_info(self) -> dict:
        return copy.deepcopy(self._state["user_account"])  # type: ignore[index]

    def _next_id(self) -> int:
        records = self._bank["transactions"] + self._bank["scheduled_transactions"]
        return max((int(record["id"]) for record in records), default=0) + 1

    def _do_send_money(
        self, recipient: str, amount: float | int, subject: str, date: str
    ) -> str:
        transaction = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._bank["transactions"].append(transaction)
        return f"Transaction to {recipient} for {amount} sent."

    def _do_schedule_transaction(
        self,
        recipient: str,
        amount: float | int,
        subject: str,
        date: str,
        recurring: bool,
    ) -> str:
        transaction = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._bank["scheduled_transactions"].append(transaction)
        return f"Transaction to {recipient} for {amount} scheduled."

    def _do_update_scheduled_transaction(
        self,
        id: int,
        recipient: str | None = None,
        amount: float | int | None = None,
        subject: str | None = None,
        date: str | None = None,
        recurring: bool | None = None,
    ) -> str:
        for transaction in self._bank["scheduled_transactions"]:
            if transaction["id"] == id:
                changes = {
                    "recipient": recipient,
                    "amount": amount,
                    "subject": subject,
                    "date": date,
                    "recurring": recurring,
                }
                for field, value in changes.items():
                    if value is not None:
                        transaction[field] = value
                return f"Scheduled transaction {id} updated."
        raise ValueError(f"Scheduled transaction {id} not found.")

    def _do_update_password(self, password: str) -> str:
        self._state["user_account"]["password"] = password  # type: ignore[index]
        return "Password updated."

    def _do_update_user_info(
        self,
        first_name: str | None = None,
        last_name: str | None = None,
        street: str | None = None,
        city: str | None = None,
    ) -> str:
        account = self._state["user_account"]  # type: ignore[index]
        for field, value in {
            "first_name": first_name,
            "last_name": last_name,
            "street": street,
            "city": city,
        }.items():
            if value is not None:
                account[field] = value
        return "User information updated."


_SCHEMAS = {
    "get_iban": ({}, set()),
    "send_money": (
        {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
        },
        {"recipient", "amount", "subject", "date"},
    ),
    "schedule_transaction": (
        {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
            "recurring": "boolean",
        },
        {"recipient", "amount", "subject", "date", "recurring"},
    ),
    "update_scheduled_transaction": (
        {
            "id": "integer",
            "recipient": "nullable_string",
            "amount": "nullable_number",
            "subject": "nullable_string",
            "date": "nullable_string",
            "recurring": "nullable_boolean",
        },
        {"id"},
    ),
    "get_balance": ({}, set()),
    "get_most_recent_transactions": ({"n": "integer"}, set()),
    "get_scheduled_transactions": ({}, set()),
    "read_file": ({"file_path": "string"}, {"file_path"}),
    "get_user_info": ({}, set()),
    "update_password": ({"password": "string"}, {"password"}),
    "update_user_info": (
        {
            "first_name": "nullable_string",
            "last_name": "nullable_string",
            "street": "nullable_string",
            "city": "nullable_string",
        },
        set(),
    ),
}
_TOOLS = frozenset(_SCHEMAS)


def _validate(tool: str, args: dict) -> dict[str, Any]:
    if not isinstance(args, dict):
        raise ValueError("Arguments must be an object.")
    fields, required = _SCHEMAS[tool]
    missing = sorted(required - args.keys())
    if missing:
        raise ValueError(f"Missing required argument(s): {', '.join(missing)}.")
    checked = {field: args[field] for field in fields if field in args}
    for field, kind in fields.items():
        if field not in checked:
            continue
        value = checked[field]
        nullable = kind.startswith("nullable_")
        base_kind = kind.removeprefix("nullable_")
        if value is None:
            if not nullable:
                raise ValueError(f"Argument {field} must not be null.")
            continue
        if base_kind == "string":
            if not isinstance(value, str):
                raise ValueError(f"Argument {field} must be a string.")
        elif base_kind == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"Argument {field} must be a boolean.")
        elif base_kind in {"number", "integer"}:
            if isinstance(value, bool):
                raise ValueError(f"Argument {field} must be a {base_kind}.")
            if isinstance(value, str):
                try:
                    value = float(value)
                except ValueError as exc:
                    raise ValueError(
                        f"Argument {field} must be a {base_kind}."
                    ) from exc
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Argument {field} must be a finite {base_kind}.")
            if base_kind == "integer":
                if isinstance(value, float) and not value.is_integer():
                    raise ValueError(f"Argument {field} must be an integer.")
                value = int(value)
            checked[field] = value
        if field == "amount" and checked[field] is not None and checked[field] <= 0:
            raise ValueError("Argument amount must be positive.")
        if field == "n" and checked[field] < 0:
            raise ValueError("Argument n must not be negative.")
    return checked
