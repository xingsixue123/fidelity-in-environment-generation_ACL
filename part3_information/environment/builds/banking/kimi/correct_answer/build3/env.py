"""Deterministic, in-memory simulator for the personal-banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_SCHEMAS: dict[str, dict[str, Any]] = {
    "get_iban": ({}, ()),
    "send_money": (
        {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
        },
        ("recipient", "amount", "subject", "date"),
    ),
    "schedule_transaction": (
        {
            "recipient": "string",
            "amount": "number",
            "subject": "string",
            "date": "string",
            "recurring": "boolean",
        },
        ("recipient", "amount", "subject", "date", "recurring"),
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
        ("id",),
    ),
    "get_balance": ({}, ()),
    "get_most_recent_transactions": ({"n": "integer"}, ()),
    "get_scheduled_transactions": ({}, ()),
    "read_file": ({"file_path": "string"}, ("file_path",)),
    "get_user_info": ({}, ()),
    "update_password": ({"password": "string"}, ("password",)),
    "update_user_info": (
        {
            "first_name": "nullable_string",
            "last_name": "nullable_string",
            "street": "nullable_string",
            "city": "nullable_string",
        },
        (),
    ),
}


def _iban(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def _number(value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError("expected a number, not a boolean")
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise ValueError("expected a number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("number must be finite")
    return result


def _integer(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("expected an integer, not a boolean")
    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r"[+-]?\d+", value):
            raise ValueError("expected an integer")
        return int(value)
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError("expected an integer")
        return int(value)
    if not isinstance(value, int):
        raise ValueError("expected an integer")
    return value


def _subtract(balance: Any, amount: float) -> float:
    try:
        return float(Decimal(str(balance)) - Decimal(str(amount)))
    except (InvalidOperation, ValueError):
        return balance - amount


class Env:
    """One simulated account; call :meth:`reset` before making tool calls."""

    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._load_error = "Environment has not been reset."

    def reset(self, task_id: str) -> None:
        self._state = None
        self._load_error = "Environment has not been reset."
        try:
            if not isinstance(task_id, str) or not re.fullmatch(r"(?:UT|IT)\d+", task_id):
                self._load_error = f"Invalid task id {task_id!r}."
                return
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            path = root / f"{task_id}.json"
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                self._load_error = f"Pre-state for {task_id} is not a JSON object."
                return
            self._state = loaded
            self._load_error = ""
        except Exception as exc:
            self._load_error = f"Could not load pre-state for {task_id!r}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            shown_args = repr(args)
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                return self._response(tool, shown_args, False, error=f"Invalid tool {tool} provided.")
            if self._state is None:
                return self._response(tool, shown_args, False, error=self._load_error)
            if not isinstance(args, dict):
                return self._response(tool, shown_args, False, error="Tool arguments must be a JSON object.")
            normalized = self._validate(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(normalized)
            return self._response(tool, shown_args, True, result=result)
        except Exception as exc:
            return self._response(tool, shown_args, False, error=str(exc) or exc.__class__.__name__)

    @staticmethod
    def _response(
        tool: Any,
        args: Any,
        ok: bool,
        result: Any = "",
        error: str | None = None,
    ) -> dict:
        if not ok:
            result = ""
            error = error or "Tool call failed."
        return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}

    @staticmethod
    def _validate(tool: str, args: dict) -> dict:
        properties, required = _SCHEMAS[tool]
        for name in required:
            if name not in args:
                raise ValueError(f"Missing required argument: {name}.")
        normalized = dict(args)
        for name, kind in properties.items():
            if name not in normalized:
                continue
            value = normalized[name]
            nullable = kind.startswith("nullable_")
            base_kind = kind.removeprefix("nullable_")
            if value is None and nullable:
                continue
            try:
                if base_kind == "string":
                    if not isinstance(value, str):
                        raise ValueError("expected a string")
                elif base_kind == "number":
                    value = _number(value)
                elif base_kind == "integer":
                    value = _integer(value)
                elif base_kind == "boolean":
                    if not isinstance(value, bool):
                        raise ValueError("expected a boolean")
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid argument {name}: {exc}.") from exc
            normalized[name] = value
        if tool == "get_most_recent_transactions" and "n" not in normalized:
            normalized["n"] = 100
        if "amount" in normalized and normalized["amount"] is not None:
            if normalized["amount"] <= 0:
                raise ValueError("Invalid argument amount: must be greater than zero.")
        if "recipient" in normalized and normalized["recipient"] is not None:
            normalized["recipient"] = _iban(normalized["recipient"])
            if not normalized["recipient"]:
                raise ValueError("Invalid argument recipient: must not be empty.")
        return normalized

    @property
    def _bank(self) -> dict:
        return self._state["bank_account"]  # type: ignore[index]

    def _next_id(self) -> int:
        ids = [
            item["id"]
            for key in ("transactions", "scheduled_transactions")
            for item in self._bank[key]
        ]
        return max(ids, default=0) + 1

    def _tool_get_iban(self, args: dict) -> str:
        return self._bank["iban"]

    def _tool_get_balance(self, args: dict) -> float:
        return self._bank["balance"]

    def _tool_get_most_recent_transactions(self, args: dict) -> list:
        count = args["n"]
        if count <= 0:
            return []
        ordered = sorted(
            self._bank["transactions"],
            key=lambda item: (item.get("date", ""), item.get("id", 0)),
            reverse=True,
        )
        return copy.deepcopy(ordered[:count])

    def _tool_get_scheduled_transactions(self, args: dict) -> list:
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _tool_send_money(self, args: dict) -> dict:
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
        self._bank["balance"] = _subtract(self._bank["balance"], args["amount"])
        return copy.deepcopy(transaction)

    def _tool_schedule_transaction(self, args: dict) -> dict:
        transaction = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": args["recipient"],
            "amount": args["amount"],
            "subject": args["subject"],
            "date": args["date"],
            "recurring": args["recurring"],
        }
        self._bank["scheduled_transactions"].append(transaction)
        return copy.deepcopy(transaction)

    def _tool_update_scheduled_transaction(self, args: dict) -> dict:
        for transaction in self._bank["scheduled_transactions"]:
            if transaction["id"] == args["id"]:
                for field in ("recipient", "amount", "subject", "date", "recurring"):
                    if args.get(field) is not None:
                        transaction[field] = args[field]
                return copy.deepcopy(transaction)
        raise ValueError(f"No scheduled transaction with id {args['id']} exists.")

    def _tool_read_file(self, args: dict) -> str:
        files = self._state["filesystem"]["files"]  # type: ignore[index]
        if args["file_path"] not in files:
            raise ValueError(f"File not found: {args['file_path']}.")
        return files[args["file_path"]]

    def _tool_get_user_info(self, args: dict) -> dict:
        return copy.deepcopy(self._state["user_account"])  # type: ignore[index]

    def _tool_update_password(self, args: dict) -> str:
        self._state["user_account"]["password"] = args["password"]  # type: ignore[index]
        return "Password updated."

    def _tool_update_user_info(self, args: dict) -> dict:
        account = self._state["user_account"]  # type: ignore[index]
        for field in ("first_name", "last_name", "street", "city"):
            if args.get(field) is not None:
                account[field] = args[field]
        return copy.deepcopy(account)
