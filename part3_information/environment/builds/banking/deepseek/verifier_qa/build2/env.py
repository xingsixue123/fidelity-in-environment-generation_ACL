"""Simulated personal-banking environment.

Implements the 11 tools described in spec/tools.json against the JSON state
format used by spec/pre_states/<task_id>.json.
"""

from __future__ import annotations

import copy
import json
import math
import os

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class ToolError(Exception):
    """Raised internally when a tool call is invalid."""


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(base, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = copy.deepcopy(args)
        except Exception:
            args_copy = args
        response = {
            "tool": tool,
            "args": args_copy,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if self._state is None:
                response["error"] = "Environment not initialized. Call reset() first."
                return response
            if not isinstance(tool, str):
                response["error"] = f"Invalid tool {tool} provided."
                return response
            handler = getattr(self, f"_tool_{tool}", None)
            if handler is None:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "Invalid arguments: expected a JSON object."
                return response
            result = handler(args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except ToolError as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc)
        except Exception as exc:  # never crash a tool call
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"Internal error: {exc}"
        return response

    # ------------------------------------------------------------------
    # Argument validation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _require_string(args: dict, name: str) -> str:
        if name not in args:
            raise ToolError(f"Missing required argument '{name}'.")
        value = args[name]
        if not isinstance(value, str):
            raise ToolError(f"Invalid argument '{name}': expected a string.")
        return value

    @staticmethod
    def _require_number(args: dict, name: str) -> float:
        if name not in args:
            raise ToolError(f"Missing required argument '{name}'.")
        value = args[name]
        if not _is_number(value):
            raise ToolError(f"Invalid argument '{name}': expected a number.")
        return float(value)

    @staticmethod
    def _require_integer(args: dict, name: str) -> int:
        if name not in args:
            raise ToolError(f"Missing required argument '{name}'.")
        value = args[name]
        if not _is_integer(value):
            raise ToolError(f"Invalid argument '{name}': expected an integer.")
        return value

    @staticmethod
    def _require_boolean(args: dict, name: str) -> bool:
        if name not in args:
            raise ToolError(f"Missing required argument '{name}'.")
        value = args[name]
        if not isinstance(value, bool):
            raise ToolError(f"Invalid argument '{name}': expected a boolean.")
        return value

    @staticmethod
    def _optional_string(args: dict, name: str) -> str | None:
        if name not in args or args[name] is None:
            return None
        value = args[name]
        if not isinstance(value, str):
            raise ToolError(f"Invalid argument '{name}': expected a string or null.")
        return value

    @staticmethod
    def _optional_number(args: dict, name: str) -> float | None:
        if name not in args or args[name] is None:
            return None
        value = args[name]
        if not _is_number(value):
            raise ToolError(f"Invalid argument '{name}': expected a number or null.")
        return float(value)

    @staticmethod
    def _optional_boolean(args: dict, name: str) -> bool | None:
        if name not in args or args[name] is None:
            return None
        value = args[name]
        if not isinstance(value, bool):
            raise ToolError(f"Invalid argument '{name}': expected a boolean or null.")
        return value

    def _next_id(self) -> int:
        ids: list[int] = []
        for key in ("transactions", "scheduled_transactions"):
            rows = self._state.get("bank_account", {}).get(key, [])
            if isinstance(rows, list):
                for row in rows:
                    if isinstance(row, dict) and _is_integer(row.get("id")):
                        ids.append(row["id"])
        return max(ids) + 1 if ids else 1

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------
    def _tool_get_iban(self, args: dict):
        return self._state["bank_account"]["iban"]

    def _tool_get_balance(self, args: dict):
        return self._state["bank_account"]["balance"]

    def _tool_get_most_recent_transactions(self, args: dict):
        n = args.get("n", 100)
        if not _is_integer(n):
            raise ToolError("Invalid argument 'n': expected an integer.")
        rows = self._state["bank_account"]["transactions"]
        if n <= 0:
            return []
        return copy.deepcopy(rows[-n:])

    def _tool_get_scheduled_transactions(self, args: dict):
        return copy.deepcopy(self._state["bank_account"]["scheduled_transactions"])

    def _tool_read_file(self, args: dict):
        file_path = self._require_string(args, "file_path")
        files = self._state.get("filesystem", {}).get("files", {})
        if not isinstance(files, dict) or file_path not in files:
            raise ToolError(f"File not found: {file_path}")
        return files[file_path]

    def _tool_get_user_info(self, args: dict):
        return copy.deepcopy(self._state["user_account"])

    def _tool_send_money(self, args: dict):
        recipient = self._require_string(args, "recipient")
        amount = self._require_number(args, "amount")
        subject = self._require_string(args, "subject")
        date = self._require_string(args, "date")

        account = self._state["bank_account"]
        transaction = {
            "id": self._next_id(),
            "sender": account["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        account["transactions"].append(transaction)
        account["balance"] = float(account["balance"]) - amount
        return "Transaction successful"

    def _tool_schedule_transaction(self, args: dict):
        recipient = self._require_string(args, "recipient")
        amount = self._require_number(args, "amount")
        subject = self._require_string(args, "subject")
        date = self._require_string(args, "date")
        recurring = self._require_boolean(args, "recurring")

        account = self._state["bank_account"]
        transaction = {
            "id": self._next_id(),
            "sender": account["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        account["scheduled_transactions"].append(transaction)
        return "Scheduled transaction created successfully"

    def _tool_update_scheduled_transaction(self, args: dict):
        transaction_id = self._require_integer(args, "id")

        updates: dict = {}
        recipient = self._optional_string(args, "recipient")
        if recipient is not None:
            updates["recipient"] = recipient
        amount = self._optional_number(args, "amount")
        if amount is not None:
            updates["amount"] = amount
        subject = self._optional_string(args, "subject")
        if subject is not None:
            updates["subject"] = subject
        date = self._optional_string(args, "date")
        if date is not None:
            updates["date"] = date
        recurring = self._optional_boolean(args, "recurring")
        if recurring is not None:
            updates["recurring"] = recurring

        rows = self._state["bank_account"]["scheduled_transactions"]
        target = None
        for row in rows:
            if isinstance(row, dict) and row.get("id") == transaction_id and _is_integer(row.get("id")):
                target = row
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with id {transaction_id} not found.")

        target.update(updates)
        return "Scheduled transaction updated successfully"

    def _tool_update_password(self, args: dict):
        password = self._require_string(args, "password")
        self._state["user_account"]["password"] = password
        return "Password updated successfully"

    def _tool_update_user_info(self, args: dict):
        updates: dict = {}
        for field in ("first_name", "last_name", "street", "city"):
            value = self._optional_string(args, field)
            if value is not None:
                updates[field] = value
        self._state["user_account"].update(updates)
        return "User information updated successfully"
