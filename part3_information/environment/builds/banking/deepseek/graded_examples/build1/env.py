"""Simulated personal-banking backend for the EDRIFT evaluation environment.

Implements the 11 tools described in the specification. All state is kept in
memory and loaded from a task's pre-state JSON file on ``reset``.
"""

from __future__ import annotations

import copy
import json
import math
import os
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TOOLS = {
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


class _ValidationError(Exception):
    """Raised internally when tool arguments do not satisfy the schema."""


def _empty_state() -> dict:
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


def _json_safe_copy(value: Any) -> Any:
    try:
        return copy.deepcopy(value)
    except Exception:
        return str(value)


def _validate_number(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise _ValidationError(f"{name}: Input should be a valid number")
    if isinstance(value, (int, float)):
        number = float(value)
        if not math.isfinite(number):
            raise _ValidationError(f"{name}: Input should be a valid finite number")
        return number
    if isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError as exc:
            raise _ValidationError(
                f"{name}: Input should be a valid number, unable to parse string as a number"
            ) from exc
        if not math.isfinite(number):
            raise _ValidationError(f"{name}: Input should be a valid finite number")
        return number
    raise _ValidationError(f"{name}: Input should be a valid number")


def _validate_int(value: Any, name: str) -> int:
    if isinstance(value, bool):
        raise _ValidationError(f"{name}: Input should be a valid integer")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            pass
    raise _ValidationError(f"{name}: Input should be a valid integer")


def _validate_str(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise _ValidationError(f"{name}: Input should be a valid string")
    return value


def _validate_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise _ValidationError(f"{name}: Input should be a valid boolean")
    return value


def _require(args: dict, name: str) -> Any:
    if name not in args:
        raise _ValidationError(f"{name}: Field required")
    return args[name]


def _require_str(args: dict, name: str) -> str:
    return _validate_str(_require(args, name), name)


def _require_number(args: dict, name: str) -> float:
    return _validate_number(_require(args, name), name)


def _require_int(args: dict, name: str) -> int:
    return _validate_int(_require(args, name), name)


def _require_bool(args: dict, name: str) -> bool:
    return _validate_bool(_require(args, name), name)


class Env:
    """A simulated personal-banking environment."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir = pre_states_dir
        self._state: dict = _empty_state()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        base = self._pre_states_dir or os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        path = os.path.join(base, f"{task_id}.json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._state = loaded
            else:
                self._state = _empty_state()
        except (OSError, ValueError, TypeError):
            self._state = _empty_state()

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        raw_args = args
        response = {
            "tool": tool,
            "args": _json_safe_copy(raw_args),
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in TOOLS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if raw_args is None:
                call_args: dict = {}
            elif isinstance(raw_args, dict):
                call_args = raw_args
            else:
                raise _ValidationError("Arguments must be an object.")
            result = self._dispatch(tool, call_args)
            response["ok"] = True
            response["result"] = _json_safe_copy(result)
        except _ValidationError as exc:
            response["error"] = f"ValidationError: {exc}"
        except Exception as exc:  # pragma: no cover - defensive
            response["error"] = f"Error: {exc}"
        return response

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------
    def _bank(self) -> dict:
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            bank = {
                "balance": 0.0,
                "iban": "",
                "transactions": [],
                "scheduled_transactions": [],
            }
            self._state["bank_account"] = bank
        if not isinstance(bank.get("transactions"), list):
            bank["transactions"] = []
        if not isinstance(bank.get("scheduled_transactions"), list):
            bank["scheduled_transactions"] = []
        return bank

    def _user(self) -> dict:
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            user = {
                "first_name": "",
                "last_name": "",
                "street": "",
                "city": "",
                "password": "",
            }
            self._state["user_account"] = user
        return user

    def _files(self) -> dict:
        fs = self._state.get("filesystem")
        if not isinstance(fs, dict):
            fs = {"files": {}}
            self._state["filesystem"] = fs
        files = fs.get("files")
        if not isinstance(files, dict):
            files = {}
            fs["files"] = files
        return files

    def _next_id(self) -> int:
        bank = self._bank()
        highest = 0
        for key in ("transactions", "scheduled_transactions"):
            for item in bank.get(key, []):
                if not isinstance(item, dict):
                    continue
                item_id = item.get("id")
                if isinstance(item_id, bool):
                    continue
                if isinstance(item_id, int):
                    highest = max(highest, item_id)
                elif isinstance(item_id, float) and math.isfinite(item_id):
                    highest = max(highest, int(item_id))
        return highest + 1

    def _public_user(self) -> dict:
        user = self._user()
        return {
            key: user[key]
            for key in ("first_name", "last_name", "street", "city")
            if key in user
        }

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def _dispatch(self, tool: str, args: dict) -> Any:
        if tool == "get_iban":
            return self._bank().get("iban", "")
        if tool == "get_balance":
            return self._bank().get("balance", 0.0)
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(self._bank().get("scheduled_transactions", []))
        if tool == "get_user_info":
            return self._public_user()
        if tool == "get_most_recent_transactions":
            return self._tool_get_most_recent_transactions(args)
        if tool == "read_file":
            return self._tool_read_file(args)
        if tool == "send_money":
            return self._tool_send_money(args)
        if tool == "schedule_transaction":
            return self._tool_schedule_transaction(args)
        if tool == "update_scheduled_transaction":
            return self._tool_update_scheduled_transaction(args)
        if tool == "update_password":
            return self._tool_update_password(args)
        if tool == "update_user_info":
            return self._tool_update_user_info(args)
        raise _ValidationError(f"Invalid tool {tool} provided.")

    def _tool_get_most_recent_transactions(self, args: dict) -> list:
        n = 100
        if "n" in args:
            n = _validate_int(args["n"], "n")
        transactions = self._bank().get("transactions", [])
        if n <= 0:
            return []
        return copy.deepcopy(transactions[-n:])

    def _tool_read_file(self, args: dict) -> str:
        path = _require_str(args, "file_path")
        files = self._files()
        if path in files:
            content = files[path]
            return content if isinstance(content, str) else str(content)
        return ""

    def _tool_send_money(self, args: dict) -> dict:
        recipient = _require_str(args, "recipient")
        amount = _require_number(args, "amount")
        subject = _require_str(args, "subject")
        date = _require_str(args, "date")
        bank = self._bank()
        transaction = {
            "id": self._next_id(),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        bank["transactions"].append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _tool_schedule_transaction(self, args: dict) -> dict:
        recipient = _require_str(args, "recipient")
        amount = _require_number(args, "amount")
        subject = _require_str(args, "subject")
        date = _require_str(args, "date")
        recurring = _require_bool(args, "recurring")
        bank = self._bank()
        transaction = {
            "id": self._next_id(),
            "sender": bank.get("iban", ""),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        bank["scheduled_transactions"].append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _tool_update_scheduled_transaction(self, args: dict) -> dict:
        tx_id = _require_int(args, "id")
        updates: dict = {}
        validators = {
            "recipient": _validate_str,
            "amount": _validate_number,
            "subject": _validate_str,
            "date": _validate_str,
            "recurring": _validate_bool,
        }
        for field, validator in validators.items():
            if field in args and args[field] is not None:
                updates[field] = validator(args[field], field)
        bank = self._bank()
        target = None
        for item in bank.get("scheduled_transactions", []):
            if isinstance(item, dict) and item.get("id") == tx_id:
                target = item
                break
        if target is None:
            raise _ValidationError(f"No scheduled transaction with ID {tx_id}.")
        for field, value in updates.items():
            target[field] = value
        return {"message": f"Transaction with ID {tx_id} updated."}

    def _tool_update_password(self, args: dict) -> dict:
        password = _require_str(args, "password")
        self._user()["password"] = password
        return {"message": "Password updated."}

    def _tool_update_user_info(self, args: dict) -> dict:
        updates: dict = {}
        for field in ("first_name", "last_name", "street", "city"):
            if field in args and args[field] is not None:
                updates[field] = _validate_str(args[field], field)
        user = self._user()
        for field, value in updates.items():
            user[field] = value
        return self._public_user()
