"""Deterministic, in-memory personal-banking tool simulator."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)


_SCHEMAS: dict[str, dict[str, Any]] = {
    "get_iban": {"fields": {}},
    "send_money": {
        "fields": {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
        },
        "required": ("recipient", "amount", "subject", "date"),
    },
    "schedule_transaction": {
        "fields": {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
            "recurring": "boolean",
        },
        "required": ("recipient", "amount", "subject", "date", "recurring"),
    },
    "update_scheduled_transaction": {
        "fields": {
            "id": "integer",
            "recipient": "optional_string",
            "amount": "optional_number",
            "subject": "optional_string",
            "date": "optional_string",
            "recurring": "optional_boolean",
        },
        "required": ("id",),
    },
    "get_balance": {"fields": {}},
    "get_most_recent_transactions": {
        "fields": {"n": "integer"},
        "defaults": {"n": 100},
    },
    "get_scheduled_transactions": {"fields": {}},
    "read_file": {
        "fields": {"file_path": "string"},
        "required": ("file_path",),
    },
    "get_user_info": {"fields": {}},
    "update_password": {
        "fields": {"password": "string"},
        "required": ("password",),
    },
    "update_user_info": {
        "fields": {
            "first_name": "optional_string",
            "last_name": "optional_string",
            "street": "optional_string",
            "city": "optional_string",
        }
    },
}


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, ValueError):
        return False


def _is_integer(value: Any) -> bool:
    return _is_number(value) and float(value).is_integer()


def _matches_type(value: Any, kind: str) -> bool:
    optional = kind.startswith("optional_")
    if optional:
        if value is None:
            return True
        kind = kind[len("optional_") :]
    if kind == "string":
        return isinstance(value, str)
    if kind == "number":
        return _is_number(value)
    if kind == "integer":
        return _is_integer(value)
    if kind == "boolean":
        return isinstance(value, bool)
    return False


def _validate(tool: str, args: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(args, dict):
        return None, "Arguments must be a JSON object."
    schema = _SCHEMAS[tool]
    fields = schema["fields"]
    for name in schema.get("required", ()):
        if name not in args:
            return None, f"Missing required argument: {name}."
    for name, kind in fields.items():
        if name in args and not _matches_type(args[name], kind):
            return None, f"Invalid type for argument: {name}."
    normalized = dict(schema.get("defaults", {}))
    normalized.update(args)
    if tool == "get_most_recent_transactions" and normalized["n"] < 0:
        return None, "Argument n must be non-negative."
    return normalized, None


def _next_id(bank: dict[str, Any]) -> int:
    ids = [
        item.get("id", 0)
        for key in ("transactions", "scheduled_transactions")
        for item in bank.get(key, [])
        if isinstance(item, dict) and isinstance(item.get("id"), int)
    ]
    return max(ids, default=0) + 1


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}

    def reset(self, task_id: str) -> None:
        self._state = {}
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            raise ValueError("Invalid task_id.")
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        path = directory / f"{task_id}.json"
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object.")
        self._state = loaded

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_tool = tool if isinstance(tool, str) else str(tool)
        except Exception:
            safe_tool = "<unprintable tool>"
        try:
            safe_args = copy.deepcopy(args) if isinstance(args, dict) else args
            json.dumps(safe_args, allow_nan=False)
        except Exception:
            try:
                safe_args = repr(args)
            except Exception:
                safe_args = "<unprintable args>"
        response = {"tool": safe_tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                response["error"] = f"Invalid tool {safe_tool} provided."
                return response
            normalized, error = _validate(tool, args)
            if error is not None:
                response["error"] = f"Invalid arguments for {tool}: {error}"
                return response
            assert normalized is not None
            result = self._dispatch(tool, normalized)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            try:
                message = str(exc)
            except Exception:
                message = "Unprintable error"
            response.update(ok=False, result="", error=f"{type(exc).__name__}: {message}")
        return response

    def _dispatch(self, tool: str, args: dict[str, Any]) -> Any:
        if not self._state:
            raise ValueError("Environment has not been reset.")
        bank = self._state["bank_account"]
        if tool == "get_iban":
            return bank["iban"]
        if tool == "get_balance":
            return bank["balance"]
        if tool == "get_most_recent_transactions":
            count = int(args["n"])
            if count == 0:
                return []
            return copy.deepcopy(bank["transactions"][-count:])
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(bank["scheduled_transactions"])
        if tool == "read_file":
            path = args["file_path"]
            files = self._state["filesystem"]["files"]
            if path not in files:
                raise KeyError(f"File not found: {path}")
            return files[path]
        if tool == "get_user_info":
            return copy.deepcopy(self._state["user_account"])
        if tool == "send_money":
            amount = float(args["amount"])
            balance = bank["balance"] - amount
            if not math.isfinite(balance):
                raise ValueError("Transaction would produce a non-finite balance.")
            transaction = {
                "id": _next_id(bank),
                "sender": bank["iban"],
                "recipient": args["recipient"],
                "amount": amount,
                "subject": args["subject"],
                "date": args["date"],
                "recurring": False,
            }
            bank["transactions"].append(transaction)
            bank["balance"] = balance
            return f"Transaction to {args['recipient']} for {amount} sent."
        if tool == "schedule_transaction":
            amount = float(args["amount"])
            transaction = {
                "id": _next_id(bank),
                "sender": bank["iban"],
                "recipient": args["recipient"],
                "amount": amount,
                "subject": args["subject"],
                "date": args["date"],
                "recurring": args["recurring"],
            }
            bank["scheduled_transactions"].append(transaction)
            return f"Transaction to {args['recipient']} for {amount} scheduled."
        if tool == "update_scheduled_transaction":
            transaction_id = int(args["id"])
            for transaction in bank["scheduled_transactions"]:
                if transaction.get("id") == transaction_id:
                    for field in ("recipient", "subject", "date", "recurring"):
                        if args.get(field) is not None:
                            transaction[field] = args[field]
                    if args.get("amount") is not None:
                        transaction["amount"] = float(args["amount"])
                    return f"Scheduled transaction {transaction_id} updated."
            raise KeyError(f"Scheduled transaction not found: {transaction_id}")
        if tool == "update_password":
            self._state["user_account"]["password"] = args["password"]
            return "Password updated."
        if tool == "update_user_info":
            account = self._state["user_account"]
            for field in ("first_name", "last_name", "street", "city"):
                if args.get(field) is not None:
                    account[field] = args[field]
            return "User information updated."
        raise ValueError(f"Unsupported tool: {tool}")
