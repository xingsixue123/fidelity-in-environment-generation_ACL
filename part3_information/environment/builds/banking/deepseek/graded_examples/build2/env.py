"""Simulated personal-banking backend for the evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
from typing import Any

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

USER_INFO_FIELDS = ("first_name", "last_name", "street", "city")


class ValidationError(ValueError):
    """Raised when tool arguments do not conform to the tool schema."""


class ToolError(Exception):
    """Raised for well-formed calls that cannot be completed."""


def _parse_str(value: Any, field: str) -> str:
    if isinstance(value, str):
        return value
    raise ValidationError(f"{field}: Input should be a valid string")


def _parse_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{field}: Input should be a valid number")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            raise ValidationError(
                f"{field}: Input should be a valid number, unable to parse string as a number"
            ) from None
    else:
        raise ValidationError(f"{field}: Input should be a valid number")
    if not math.isfinite(number):
        raise ValidationError(f"{field}: Input should be a finite number")
    return number


def _parse_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{field}: Input should be a valid integer")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValidationError(f"{field}: Input should be a valid integer")
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            raise ValidationError(f"{field}: Input should be a valid integer") from None
    raise ValidationError(f"{field}: Input should be a valid integer")


def _parse_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "yes", "on", "y", "t"):
            return True
        if text in ("false", "0", "no", "off", "n", "f"):
            return False
    raise ValidationError(f"{field}: Input should be a valid boolean")


class Env:
    """Deterministic tool simulator for the personal-banking benchmark."""

    _TOOLS = {
        "get_iban",
        "send_money",
        "schedule_transaction",
        "update_scheduled_transaction",
        "get_balance",
        "get_most_recent_transactions",
        "get_scheduled_transactions",
        "read_file",
        "get_user_info",
        "update_password",
        "update_user_info",
    }

    def __init__(self) -> None:
        self._state: dict | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        """Load the pre-state for ``task_id`` from EDRIFT_PRE_STATES."""
        base_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("task_id must be a non-empty string")
        path = os.path.join(base_dir, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError(f"Pre-state for {task_id} is not a JSON object")
        self._state = data

    def state(self) -> dict:
        """Return a deep copy of the full current state."""
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        """Invoke one tool. Never raises; errors are reported in the result."""
        if args is None:
            args = {}
        args_dict = args if isinstance(args, dict) else {}
        tool_name = tool if isinstance(tool, str) else str(tool)
        if not isinstance(tool, str) or tool not in self._TOOLS:
            return self._error(tool_name, args_dict, f"Invalid tool {tool_name} provided.")
        if self._state is None:
            return self._error(tool_name, args_dict, "Environment has not been reset.")
        if not isinstance(args, dict):
            return self._error(
                tool_name, args_dict, "Invalid arguments: expected a JSON object."
            )
        try:
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
        except ValidationError as exc:
            return self._error(tool_name, args_dict, f"ValidationError: {exc}")
        except ToolError as exc:
            return self._error(tool_name, args_dict, str(exc))
        except Exception as exc:
            return self._error(tool_name, args_dict, f"{type(exc).__name__}: {exc}")
        return {
            "tool": tool_name,
            "args": self._json_safe_copy(args_dict),
            "ok": True,
            "result": result,
            "error": None,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _error(tool: str, args: dict, message: str) -> dict:
        return {
            "tool": tool,
            "args": Env._json_safe_copy(args) if isinstance(args, dict) else {},
            "ok": False,
            "result": "",
            "error": message,
        }

    @staticmethod
    def _json_safe_copy(value: Any) -> Any:
        try:
            json.dumps(value)
            return copy.deepcopy(value)
        except (TypeError, ValueError):
            try:
                return json.loads(json.dumps(value, default=str))
            except Exception:
                return {}

    @property
    def _bank(self) -> dict:
        assert self._state is not None
        return self._state.setdefault("bank_account", {})

    @property
    def _user(self) -> dict:
        assert self._state is not None
        return self._state.setdefault("user_account", {})

    @property
    def _files(self) -> dict:
        assert self._state is not None
        fs = self._state.setdefault("filesystem", {})
        return fs.setdefault("files", {})

    def _next_id(self) -> int:
        bank = self._bank
        ids: list[int] = []
        for key in ("transactions", "scheduled_transactions"):
            for item in bank.get(key, []) or []:
                if isinstance(item, dict) and isinstance(item.get("id"), int):
                    ids.append(item["id"])
        return (max(ids) if ids else 0) + 1

    def _user_info(self) -> dict:
        user = self._user
        return {field: copy.deepcopy(user.get(field)) for field in USER_INFO_FIELDS}

    @staticmethod
    def _require(args: dict, field: str) -> Any:
        if field not in args:
            raise ValidationError(f"{field}: Field required")
        return args[field]

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------
    def _tool_get_iban(self, args: dict) -> str:
        return str(self._bank.get("iban", ""))

    def _tool_get_balance(self, args: dict) -> float:
        try:
            return float(self._bank.get("balance", 0.0))
        except (TypeError, ValueError):
            return 0.0

    def _tool_get_most_recent_transactions(self, args: dict) -> list:
        n = 100
        if "n" in args:
            n = _parse_int(args["n"], "n")
        transactions = self._bank.get("transactions", []) or []
        if n <= 0:
            return []
        return copy.deepcopy(transactions[-n:])

    def _tool_get_scheduled_transactions(self, args: dict) -> list:
        return copy.deepcopy(self._bank.get("scheduled_transactions", []) or [])

    def _tool_read_file(self, args: dict) -> str:
        path = _parse_str(self._require(args, "file_path"), "file_path")
        content = self._files.get(path, "")
        return content if isinstance(content, str) else str(content)

    def _tool_get_user_info(self, args: dict) -> dict:
        return self._user_info()

    def _tool_update_password(self, args: dict) -> dict:
        password = _parse_str(self._require(args, "password"), "password")
        self._user["password"] = password
        return {"message": "Password updated."}

    def _tool_update_user_info(self, args: dict) -> dict:
        updates: dict[str, str] = {}
        for field in USER_INFO_FIELDS:
            if field in args and args[field] is not None:
                updates[field] = _parse_str(args[field], field)
        for field, value in updates.items():
            self._user[field] = value
        return self._user_info()

    def _tool_send_money(self, args: dict) -> dict:
        recipient = _parse_str(self._require(args, "recipient"), "recipient")
        amount = _parse_number(self._require(args, "amount"), "amount")
        subject = _parse_str(self._require(args, "subject"), "subject")
        date = _parse_str(self._require(args, "date"), "date")

        transaction = {
            "id": self._next_id(),
            "sender": self._bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._bank.setdefault("transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _tool_schedule_transaction(self, args: dict) -> dict:
        recipient = _parse_str(self._require(args, "recipient"), "recipient")
        amount = _parse_number(self._require(args, "amount"), "amount")
        subject = _parse_str(self._require(args, "subject"), "subject")
        date = _parse_str(self._require(args, "date"), "date")
        recurring = _parse_bool(self._require(args, "recurring"), "recurring")

        transaction = {
            "id": self._next_id(),
            "sender": self._bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._bank.setdefault("scheduled_transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _tool_update_scheduled_transaction(self, args: dict) -> dict:
        transaction_id = _parse_int(self._require(args, "id"), "id")
        updates: dict[str, Any] = {}
        if "recipient" in args and args["recipient"] is not None:
            updates["recipient"] = _parse_str(args["recipient"], "recipient")
        if "amount" in args and args["amount"] is not None:
            updates["amount"] = _parse_number(args["amount"], "amount")
        if "subject" in args and args["subject"] is not None:
            updates["subject"] = _parse_str(args["subject"], "subject")
        if "date" in args and args["date"] is not None:
            updates["date"] = _parse_str(args["date"], "date")
        if "recurring" in args and args["recurring"] is not None:
            updates["recurring"] = _parse_bool(args["recurring"], "recurring")

        scheduled = self._bank.get("scheduled_transactions", []) or []
        target = next(
            (
                item
                for item in scheduled
                if isinstance(item, dict) and item.get("id") == transaction_id
            ),
            None,
        )
        if target is None:
            raise ToolError(f"Transaction with ID {transaction_id} not found.")
        for field, value in updates.items():
            target[field] = value
        return {"message": f"Transaction with ID {transaction_id} updated."}
