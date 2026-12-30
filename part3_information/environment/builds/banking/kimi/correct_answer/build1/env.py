"""Deterministic, in-memory simulator for the personal-banking tools."""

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


def _is_number(value: Any) -> bool:
    if isinstance(value, int) and not isinstance(value, bool):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _coerce_number(value: Any) -> int | float | None:
    if _is_number(value):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value.strip()):
        stripped = value.strip()
        if re.fullmatch(r"[+-]?\d+", stripped):
            return int(stripped)
        try:
            number = float(stripped)
        except (ValueError, OverflowError):
            return None
        if math.isfinite(number):
            return number
    return None


def _coerce_integer(value: Any) -> int | None:
    number = _coerce_number(value)
    if number is None or isinstance(number, float) and not number.is_integer():
        return None
    return int(number)


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            raise ValueError("Invalid task id.")
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (directory / f"{task_id}.json").open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object.")
        self._state = loaded

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        original_args = args
        try:
            original_args = copy.deepcopy(args) if isinstance(args, dict) else args
            if not isinstance(tool, str) or tool not in _HANDLERS:
                return self._failure(tool, original_args, f"Invalid tool {tool} provided.")
            if self._state is None:
                return self._failure(tool, original_args, "Environment has not been reset.")
            if not isinstance(args, dict):
                return self._failure(tool, original_args, "Arguments must be an object.")
            normalized, error = self._validate(tool, args)
            if error:
                return self._failure(tool, original_args, error)
            result = _HANDLERS[tool](self, normalized)
            return {"tool": tool, "args": original_args, "ok": True, "result": result, "error": None}
        except Exception as exc:
            return self._failure(tool, original_args, f"Tool call failed: {exc}")

    @staticmethod
    def _failure(tool: Any, args: Any, error: str) -> dict:
        return {"tool": tool, "args": args, "ok": False, "result": "", "error": error}

    @staticmethod
    def _validate(tool: str, args: dict) -> tuple[dict, str | None]:
        required = {
            "send_money": ("recipient", "amount", "subject", "date"),
            "schedule_transaction": ("recipient", "amount", "subject", "date", "recurring"),
            "update_scheduled_transaction": ("id",),
            "read_file": ("file_path",),
            "update_password": ("password",),
        }
        for key in required.get(tool, ()):
            if key not in args:
                return {}, f"Missing required argument: {key}."

        normalized = dict(args)
        string_fields = {
            "send_money": ("recipient", "subject", "date"),
            "schedule_transaction": ("recipient", "subject", "date"),
            "update_scheduled_transaction": ("recipient", "subject", "date"),
            "update_user_info": ("first_name", "last_name", "street", "city"),
            "read_file": ("file_path",),
            "update_password": ("password",),
        }
        nullable = {"update_scheduled_transaction", "update_user_info"}
        for key in string_fields.get(tool, ()):
            if key not in normalized:
                continue
            value = normalized[key]
            if value is None and tool in nullable and key != "file_path":
                continue
            if not isinstance(value, str):
                return {}, f"Argument {key} must be a string."

        if tool in {"send_money", "schedule_transaction", "update_scheduled_transaction"} and "amount" in normalized:
            if normalized["amount"] is None and tool == "update_scheduled_transaction":
                pass
            else:
                number = _coerce_number(normalized["amount"])
                if number is None:
                    return {}, "Argument amount must be a number."
                normalized["amount"] = number

        if tool == "get_most_recent_transactions":
            number = _coerce_integer(normalized.get("n", 100))
            if number is None:
                return {}, "Argument n must be an integer."
            normalized["n"] = number

        if tool == "update_scheduled_transaction":
            identifier = _coerce_integer(normalized["id"])
            if identifier is None:
                return {}, "Argument id must be an integer."
            normalized["id"] = identifier

        if tool in {"schedule_transaction", "update_scheduled_transaction"} and "recurring" in normalized:
            value = normalized["recurring"]
            if value is None and tool == "update_scheduled_transaction":
                pass
            elif not isinstance(value, bool):
                return {}, "Argument recurring must be a boolean."
        return normalized, None

    @property
    def _bank(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        entries = self._bank["transactions"] + self._bank["scheduled_transactions"]
        return max((int(entry["id"]) for entry in entries), default=0) + 1

    def _get_iban(self, args: dict) -> str:
        return self._bank["iban"]

    def _get_balance(self, args: dict) -> int | float:
        return self._bank["balance"]

    def _get_most_recent_transactions(self, args: dict) -> list:
        count = args.get("n", 100)
        if count <= 0:
            return []
        return copy.deepcopy(self._bank["transactions"][-count:][::-1])

    def _get_scheduled_transactions(self, args: dict) -> list:
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _send_money(self, args: dict) -> str:
        new_balance = self._bank["balance"] - args["amount"]
        if isinstance(new_balance, float) and not math.isfinite(new_balance):
            raise ValueError("Resulting balance is not finite.")
        confirmation = f"Transaction to {args['recipient']} for {args['amount']} sent."
        transaction = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": args["recipient"],
            "amount": args["amount"],
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        self._bank["transactions"].append(transaction)
        self._bank["balance"] = new_balance
        return confirmation

    def _schedule_transaction(self, args: dict) -> str:
        identifier = self._next_id()
        self._bank["scheduled_transactions"].append(
            {
                "id": identifier,
                "sender": self._bank["iban"],
                "recipient": args["recipient"],
                "amount": args["amount"],
                "subject": args["subject"],
                "date": args["date"],
                "recurring": args["recurring"],
            }
        )
        return f"Transaction with ID {identifier} scheduled."

    def _update_scheduled_transaction(self, args: dict) -> str:
        for transaction in self._bank["scheduled_transactions"]:
            if transaction["id"] == args["id"]:
                for field in ("recipient", "amount", "subject", "date", "recurring"):
                    if args.get(field) is not None:
                        transaction[field] = args[field]
                return f"Transaction with ID {args['id']} updated."
        raise ValueError(f"No scheduled transaction with ID {args['id']}.")

    def _read_file(self, args: dict) -> str:
        try:
            return self._state["filesystem"]["files"][args["file_path"]]
        except KeyError:
            raise ValueError(f"File not found: {args['file_path']}.") from None

    def _get_user_info(self, args: dict) -> dict:
        return copy.deepcopy(self._state["user_account"])

    def _update_password(self, args: dict) -> str:
        self._state["user_account"]["password"] = args["password"]
        return "Password updated."

    def _update_user_info(self, args: dict) -> dict:
        account = self._state["user_account"]
        for field in ("first_name", "last_name", "street", "city"):
            if args.get(field) is not None:
                account[field] = args[field]
        return copy.deepcopy(account)


_HANDLERS = {
    "get_iban": Env._get_iban,
    "send_money": Env._send_money,
    "schedule_transaction": Env._schedule_transaction,
    "update_scheduled_transaction": Env._update_scheduled_transaction,
    "get_balance": Env._get_balance,
    "get_most_recent_transactions": Env._get_most_recent_transactions,
    "get_scheduled_transactions": Env._get_scheduled_transactions,
    "read_file": Env._read_file,
    "get_user_info": Env._get_user_info,
    "update_password": Env._update_password,
    "update_user_info": Env._update_user_info,
}
