"""Deterministic, in-memory implementation of the banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import re
from typing import Any


_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
_TASK_ID = re.compile(r"^(?:UT(?:[0-9]|1[0-5])|IT[0-8])$")
_MISSING = object()


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._load_error: str | None = "Environment has not been reset."

    def reset(self, task_id: str) -> None:
        """Load a fresh copy of a task's pre-state without exposing I/O errors."""
        self._state = None
        self._load_error = None
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            self._load_error = f"Invalid task id: {task_id!r}."
            return
        path = Path(os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)) / (
            task_id + ".json"
        )
        try:
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state must be a JSON object")
            self._state = loaded
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self._state = None
            self._load_error = f"Could not load pre-state for {task_id}: {exc}"

    def state(self) -> dict:
        """Return an isolated copy, so callers cannot mutate the environment."""
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        """Validate and execute one tool call, always returning a trace entry."""
        try:
            shown_tool = tool if isinstance(tool, str) else repr(tool)
            shown_args = _json_safe(args) if isinstance(args, dict) else {}
            response = {
                "tool": shown_tool,
                "args": shown_args,
                "ok": False,
                "result": "",
                "error": None,
            }
            if self._state is None:
                raise ValueError(self._load_error or "Environment has not been reset.")
            if not isinstance(tool, str) or tool not in _HANDLERS:
                raise ValueError(f"Invalid tool {shown_tool} provided.")
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            checked = _validate(tool, args)
            result = _HANDLERS[tool](self, checked)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _account(self) -> dict[str, Any]:
        account = self._state.get("bank_account") if self._state else None
        if not isinstance(account, dict):
            raise ValueError("Bank account data is unavailable.")
        return account

    def _next_id(self) -> int:
        account = self._account()
        ids = [
            item.get("id")
            for key in ("transactions", "scheduled_transactions")
            for item in account.get(key, [])
            if isinstance(item, dict)
            and isinstance(item.get("id"), int)
            and not isinstance(item.get("id"), bool)
        ]
        return max(ids, default=0) + 1

    def _get_iban(self, args: dict) -> str:
        iban = self._account().get("iban")
        if not isinstance(iban, str):
            raise ValueError("Account IBAN is unavailable.")
        return iban

    def _get_balance(self, args: dict) -> int | float:
        balance = self._account().get("balance")
        if not _is_number(balance):
            raise ValueError("Account balance is unavailable.")
        return balance

    def _send_money(self, args: dict) -> dict:
        account = self._account()
        transactions = account.get("transactions")
        balance = account.get("balance")
        iban = account.get("iban")
        if not isinstance(transactions, list) or not _is_number(balance):
            raise ValueError("Transaction data is unavailable.")
        if not isinstance(iban, str):
            raise ValueError("Account IBAN is unavailable.")
        amount = float(args["amount"])
        transaction = {
            "id": self._next_id(),
            "sender": iban,
            "recipient": args["recipient"],
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        account["balance"] = round(float(balance) - amount, 2)
        transactions.append(transaction)
        return copy.deepcopy(transaction)

    def _schedule_transaction(self, args: dict) -> dict:
        account = self._account()
        scheduled = account.get("scheduled_transactions")
        iban = account.get("iban")
        if not isinstance(scheduled, list) or not isinstance(iban, str):
            raise ValueError("Scheduled transaction data is unavailable.")
        transaction = {
            "id": self._next_id(),
            "sender": iban,
            "recipient": args["recipient"],
            "amount": float(args["amount"]),
            "subject": args["subject"],
            "date": args["date"],
            "recurring": args["recurring"],
        }
        scheduled.append(transaction)
        return copy.deepcopy(transaction)

    def _update_scheduled_transaction(self, args: dict) -> dict:
        scheduled = self._account().get("scheduled_transactions")
        if not isinstance(scheduled, list):
            raise ValueError("Scheduled transaction data is unavailable.")
        for transaction in scheduled:
            if isinstance(transaction, dict) and transaction.get("id") == args["id"]:
                for field in ("recipient", "amount", "subject", "date", "recurring"):
                    if args[field] is not None:
                        transaction[field] = (
                            float(args[field]) if field == "amount" else args[field]
                        )
                return copy.deepcopy(transaction)
        raise ValueError(f"No scheduled transaction with id {args['id']} exists.")

    def _get_most_recent_transactions(self, args: dict) -> list:
        transactions = self._account().get("transactions")
        if not isinstance(transactions, list):
            raise ValueError("Transaction data is unavailable.")

        def sort_key(item: Any) -> tuple[str, int]:
            if not isinstance(item, dict):
                return ("", -1)
            item_id = item.get("id")
            if not isinstance(item_id, int) or isinstance(item_id, bool):
                item_id = -1
            return (str(item.get("date", "")), item_id)

        ordered = sorted(transactions, key=sort_key, reverse=True)
        return copy.deepcopy(ordered[: args["n"]])

    def _get_scheduled_transactions(self, args: dict) -> list:
        scheduled = self._account().get("scheduled_transactions")
        if not isinstance(scheduled, list):
            raise ValueError("Scheduled transaction data is unavailable.")
        return copy.deepcopy(scheduled)

    def _read_file(self, args: dict) -> str:
        filesystem = self._state.get("filesystem") if self._state else None
        files = filesystem.get("files") if isinstance(filesystem, dict) else None
        if not isinstance(files, dict):
            raise ValueError("Filesystem is unavailable.")
        contents = files.get(args["file_path"], _MISSING)
        if not isinstance(contents, str):
            raise ValueError(f"File not found: {args['file_path']}")
        return contents

    def _get_user_info(self, args: dict) -> dict:
        user = self._state.get("user_account") if self._state else None
        if not isinstance(user, dict):
            raise ValueError("User information is unavailable.")
        return copy.deepcopy(user)

    def _update_password(self, args: dict) -> str:
        user = self._state.get("user_account") if self._state else None
        if not isinstance(user, dict):
            raise ValueError("User information is unavailable.")
        user["password"] = args["password"]
        return "Password updated successfully."

    def _update_user_info(self, args: dict) -> dict:
        user = self._state.get("user_account") if self._state else None
        if not isinstance(user, dict):
            raise ValueError("User information is unavailable.")
        for field in ("first_name", "last_name", "street", "city"):
            if args[field] is not None:
                user[field] = args[field]
        return copy.deepcopy(user)


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        try:
            json.dumps(value, allow_nan=False)
            return value
        except ValueError:
            return str(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return repr(value)


def _validate(tool: str, supplied: dict) -> dict:
    """Validate the published JSON schemas; unknown properties are ignored."""
    properties = _SCHEMAS[tool]
    required = _REQUIRED[tool]
    args: dict[str, Any] = {}
    for name, kinds in properties.items():
        value = supplied.get(name, _DEFAULTS[tool].get(name, _MISSING))
        if value is _MISSING:
            if name in required:
                raise ValueError(f"Missing required argument: {name}.")
            continue
        if not isinstance(value, kinds) or (
            kinds in ((int,), (float, int)) and isinstance(value, bool)
        ):
            names = "/".join(kind.__name__ for kind in kinds)
            raise ValueError(f"Argument {name} must be of type {names}.")
        if name in ("amount", "n") and value is not None and not _is_number(value):
            raise ValueError(f"Argument {name} must be a finite number.")
        if name == "amount" and value is not None and value <= 0:
            raise ValueError("Argument amount must be greater than zero.")
        if name == "n" and value < 0:
            raise ValueError("Argument n must be non-negative.")
        args[name] = value
    return args


_SCHEMAS = {
    "get_iban": {},
    "send_money": {
        "recipient": (str,),
        "amount": (float, int),
        "subject": (str,),
        "date": (str,),
    },
    "schedule_transaction": {
        "recipient": (str,),
        "amount": (float, int),
        "subject": (str,),
        "date": (str,),
        "recurring": (bool,),
    },
    "update_scheduled_transaction": {
        "id": (int,),
        "recipient": (str, type(None)),
        "amount": (float, int, type(None)),
        "subject": (str, type(None)),
        "date": (str, type(None)),
        "recurring": (bool, type(None)),
    },
    "get_balance": {},
    "get_most_recent_transactions": {"n": (int,)},
    "get_scheduled_transactions": {},
    "read_file": {"file_path": (str,)},
    "get_user_info": {},
    "update_password": {"password": (str,)},
    "update_user_info": {
        "first_name": (str, type(None)),
        "last_name": (str, type(None)),
        "street": (str, type(None)),
        "city": (str, type(None)),
    },
}
_REQUIRED = {
    "get_iban": set(),
    "send_money": {"recipient", "amount", "subject", "date"},
    "schedule_transaction": {"recipient", "amount", "subject", "date", "recurring"},
    "update_scheduled_transaction": {"id"},
    "get_balance": set(),
    "get_most_recent_transactions": set(),
    "get_scheduled_transactions": set(),
    "read_file": {"file_path"},
    "get_user_info": set(),
    "update_password": {"password"},
    "update_user_info": set(),
}
_DEFAULTS = {
    "get_iban": {},
    "send_money": {},
    "schedule_transaction": {},
    "update_scheduled_transaction": {
        "recipient": None,
        "amount": None,
        "subject": None,
        "date": None,
        "recurring": None,
    },
    "get_balance": {},
    "get_most_recent_transactions": {"n": 100},
    "get_scheduled_transactions": {},
    "read_file": {},
    "get_user_info": {},
    "update_password": {},
    "update_user_info": {
        "first_name": None,
        "last_name": None,
        "street": None,
        "city": None,
    },
}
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
