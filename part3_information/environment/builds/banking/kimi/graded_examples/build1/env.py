"""Deterministic in-memory implementation of the banking tool contract."""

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
        self._loaded = False

    def reset(self, task_id: str) -> None:
        """Load a fresh copy of a task pre-state, without retaining mutations."""
        self._state = _empty_state()
        self._loaded = False
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            return
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        try:
            with (root / f"{task_id}.json").open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                return
            self._state = loaded
            self._loaded = True
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        """Execute one call; all ordinary failures are returned, never raised."""
        response = {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str):
                response["error"] = "Invalid tool provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "Arguments must be an object."
                return response
            handlers = {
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
            handler = handlers.get(tool)
            if handler is None:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not self._loaded:
                response["error"] = "Environment has not been reset to a valid task."
                return response
            response["result"] = handler(args)
            response["ok"] = True
        except (ValueError, TypeError, KeyError, IndexError, OverflowError) as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"Tool error: {exc}"
        return response

    @staticmethod
    def _string(args: dict, name: str) -> str:
        if name not in args or not isinstance(args[name], str):
            raise ValueError(f"Argument {name} must be a string.")
        return args[name]

    @staticmethod
    def _number(args: dict, name: str) -> float:
        if name not in args or isinstance(args[name], bool) or not isinstance(
            args[name], (int, float)
        ):
            raise ValueError(f"Argument {name} must be a number.")
        value = float(args[name])
        if not math.isfinite(value):
            raise ValueError(f"Argument {name} must be finite.")
        return value

    @staticmethod
    def _integer(args: dict, name: str, default: Any = None) -> int:
        if name not in args:
            if default is not None:
                return default
            raise ValueError(f"Missing required argument {name}.")
        value = args[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Argument {name} must be an integer.")
        if isinstance(value, float) and (not math.isfinite(value) or not value.is_integer()):
            raise ValueError(f"Argument {name} must be an integer.")
        return int(value)

    @staticmethod
    def _boolean(args: dict, name: str) -> bool:
        if name not in args or not isinstance(args[name], bool):
            raise ValueError(f"Argument {name} must be a boolean.")
        return args[name]

    def _get_iban(self, args: dict) -> str:
        return self._state["bank_account"]["iban"]

    def _get_balance(self, args: dict) -> float:
        return self._state["bank_account"]["balance"]

    def _next_id(self) -> int:
        bank = self._state["bank_account"]
        ids = [
            item["id"]
            for item in bank["transactions"] + bank["scheduled_transactions"]
            if isinstance(item.get("id"), int)
        ]
        return max(ids, default=0) + 1

    def _send_money(self, args: dict) -> dict:
        recipient = self._string(args, "recipient")
        amount = self._number(args, "amount")
        subject = self._string(args, "subject")
        date = self._string(args, "date")
        bank = self._state["bank_account"]
        bank["transactions"].append(
            {
                "id": self._next_id(),
                "sender": bank["iban"],
                "recipient": recipient,
                "amount": amount,
                "subject": subject,
                "date": date,
                "recurring": False,
            }
        )
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _schedule_transaction(self, args: dict) -> dict:
        recipient = self._string(args, "recipient")
        amount = self._number(args, "amount")
        subject = self._string(args, "subject")
        date = self._string(args, "date")
        recurring = self._boolean(args, "recurring")
        bank = self._state["bank_account"]
        bank["scheduled_transactions"].append(
            {
                "id": self._next_id(),
                "sender": bank["iban"],
                "recipient": recipient,
                "amount": amount,
                "subject": subject,
                "date": date,
                "recurring": recurring,
            }
        )
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _update_scheduled_transaction(self, args: dict) -> dict:
        transaction_id = self._integer(args, "id")
        scheduled = self._state["bank_account"]["scheduled_transactions"]
        transaction = next((item for item in scheduled if item.get("id") == transaction_id), None)
        if transaction is None:
            raise ValueError(f"No scheduled transaction with ID {transaction_id}.")
        for field in ("recipient", "subject", "date"):
            if field in args and args[field] is not None:
                transaction[field] = self._string(args, field)
        if "amount" in args and args["amount"] is not None:
            transaction["amount"] = self._number(args, "amount")
        if "recurring" in args and args["recurring"] is not None:
            transaction["recurring"] = self._boolean(args, "recurring")
        return {"message": f"Transaction with ID {transaction_id} updated."}

    def _get_most_recent_transactions(self, args: dict) -> list:
        count = self._integer(args, "n", 100)
        if count < 0:
            raise ValueError("Argument n must be nonnegative.")
        transactions = self._state["bank_account"]["transactions"]
        selected = [] if count == 0 else transactions[-count:]
        return copy.deepcopy(selected)

    def _get_scheduled_transactions(self, args: dict) -> list:
        return copy.deepcopy(self._state["bank_account"]["scheduled_transactions"])

    def _read_file(self, args: dict) -> str:
        path = self._string(args, "file_path")
        # The reference traces define a missing virtual file as empty content.
        return self._state["filesystem"]["files"].get(path, "")

    @staticmethod
    def _public_user(user: dict) -> dict:
        return {
            field: copy.deepcopy(user.get(field, ""))
            for field in ("first_name", "last_name", "street", "city")
        }

    def _get_user_info(self, args: dict) -> dict:
        return self._public_user(self._state["user_account"])

    def _update_password(self, args: dict) -> dict:
        self._state["user_account"]["password"] = self._string(args, "password")
        return {"message": "Password updated."}

    def _update_user_info(self, args: dict) -> dict:
        user = self._state["user_account"]
        for field in ("first_name", "last_name", "street", "city"):
            if field in args and args[field] is not None:
                user[field] = self._string(args, field)
        return self._public_user(user)
