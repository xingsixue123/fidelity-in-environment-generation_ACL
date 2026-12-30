"""Deterministic, in-memory simulator for the personal-banking tools."""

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
TASK_IDS = frozenset({f"UT{i}" for i in range(16)} | {f"IT{i}" for i in range(9)})

_SCHEMAS = {
    "get_iban": ({}, set()),
    "get_balance": ({}, set()),
    "get_scheduled_transactions": ({}, set()),
    "get_user_info": ({}, set()),
    "send_money": (
        {"recipient": "string", "amount": "number", "subject": "string", "date": "string"},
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
    "get_most_recent_transactions": ({"n": "integer"}, set()),
    "read_file": ({"file_path": "string"}, {"file_path"}),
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


def _matches_type(value: Any, expected: str) -> bool:
    nullable = expected.startswith("nullable_")
    if nullable:
        if value is None:
            return True
        expected = expected[9:]
    if expected == "string":
        return isinstance(value, str)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    return False


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None

    def reset(self, task_id: str) -> None:
        """Load a fresh copy of a task's pre-state; no other persistent state exists."""
        if task_id not in TASK_IDS:
            self._state = None
            raise ValueError(f"Unknown task ID: {task_id}")
        directory = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        with (Path(directory) / f"{task_id}.json").open("r", encoding="utf-8") as source:
            self._state = json.load(source)

    def state(self) -> dict:
        """Return an isolated snapshot of the complete current state."""
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        """Validate and execute one tool call, converting every failure into a result."""
        record = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                record["error"] = f"Invalid tool {tool} provided."
                return record
            if self._state is None:
                record["error"] = "Environment has not been reset."
                return record
            if not isinstance(args, dict):
                record["error"] = "Tool arguments must be an object."
                return record
            schema, required = _SCHEMAS[tool]
            missing = sorted(required - args.keys())
            if missing:
                record["error"] = "Missing required argument(s): " + ", ".join(missing) + "."
                return record
            for name, value in args.items():
                if name in schema and not _matches_type(value, schema[name]):
                    record["error"] = f"Invalid type for argument {name}: expected {schema[name]}."
                    return record
            result = self._execute(tool, args)
            record["ok"] = True
            record["result"] = result
            record["error"] = None
        except Exception as exc:
            record["ok"] = False
            record["result"] = ""
            record["error"] = str(exc) or exc.__class__.__name__
        return record

    def _execute(self, tool: str, args: dict) -> Any:
        assert self._state is not None
        account = self._state["bank_account"]
        if tool == "get_iban":
            return account["iban"]
        if tool == "get_balance":
            return account["balance"]
        if tool == "get_user_info":
            user = self._state["user_account"]
            return {key: user[key] for key in ("first_name", "last_name", "street", "city")}
        if tool == "get_most_recent_transactions":
            count = args.get("n", 100)
            if count < 0:
                raise ValueError("n must be non-negative.")
            return copy.deepcopy(account["transactions"][-count:] if count else [])
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(account["scheduled_transactions"])
        if tool == "read_file":
            path = args["file_path"]
            files = self._state["filesystem"]["files"]
            if path not in files:
                raise ValueError(f"File not found: {path}")
            return files[path]
        if tool == "send_money":
            self._check_transfer(account, args["amount"])
            transaction = self._new_transaction(account, args, recurring=False)
            account["transactions"].append(transaction)
            account["balance"] = round(account["balance"] - args["amount"], 10)
            return copy.deepcopy(transaction)
        if tool == "schedule_transaction":
            self._check_transfer(account, args["amount"])
            transaction = self._new_transaction(account, args, recurring=args["recurring"])
            account["scheduled_transactions"].append(transaction)
            return copy.deepcopy(transaction)
        if tool == "update_scheduled_transaction":
            for transaction in account["scheduled_transactions"]:
                if transaction["id"] == args["id"]:
                    if args.get("amount") is not None:
                        self._check_transfer(account, args["amount"])
                    for field in ("recipient", "amount", "subject", "date", "recurring"):
                        if args.get(field) is not None:
                            transaction[field] = args[field]
                    return copy.deepcopy(transaction)
            raise ValueError(f"Scheduled transaction not found: {args['id']}")
        if tool == "update_password":
            self._state["user_account"]["password"] = args["password"]
            return "Password updated successfully."
        if tool == "update_user_info":
            user = self._state["user_account"]
            for field in ("first_name", "last_name", "street", "city"):
                if args.get(field) is not None:
                    user[field] = args[field]
            return {key: user[key] for key in ("first_name", "last_name", "street", "city")}
        raise ValueError(f"Invalid tool {tool} provided.")

    @staticmethod
    def _check_transfer(account: dict, amount: float) -> None:
        if amount <= 0:
            raise ValueError("Transaction amount must be greater than zero.")

    @staticmethod
    def _new_transaction(account: dict, args: dict, recurring: bool) -> dict:
        existing = account["transactions"] + account["scheduled_transactions"]
        next_id = max((row["id"] for row in existing), default=0) + 1
        return {
            "id": next_id,
            "sender": account["iban"],
            "recipient": args["recipient"],
            "amount": args["amount"],
            "subject": args["subject"],
            "date": args["date"],
            "recurring": recurring,
        }
