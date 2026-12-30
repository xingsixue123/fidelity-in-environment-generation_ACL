"""Simulated personal-banking backend for the evaluation environment."""

from __future__ import annotations

import ast
import copy
import json
import math
import os


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TOOL_NAMES = {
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


class ValidationError(Exception):
    """Raised when a tool call fails argument validation."""


class ToolExecutionError(Exception):
    """Raised when a validated tool call fails while executing."""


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


def _normalize_string_arg(value):
    if isinstance(value, str) and value.lstrip().startswith("[") and value.rstrip().endswith("]"):
        try:
            parsed = ast.literal_eval(value)
        except Exception:
            return value
        if isinstance(parsed, list):
            return parsed
    return value


def _normalize_args(args):
    if not isinstance(args, dict):
        return args
    return {key: _normalize_string_arg(value) for key, value in args.items()}


def _require(args: dict, key: str):
    if key not in args or args[key] is None:
        raise ValidationError(f"Missing required argument '{key}'.")
    return args[key]


def _as_string(value, name: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"Argument '{name}' must be a string.")
    return value


def _as_float(value, name: str) -> float:
    if value is None:
        raise ValidationError(f"Argument '{name}' must be a number.")
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int):
        try:
            return float(value)
        except OverflowError:
            return math.inf if value > 0 else -math.inf
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        if not value.isascii():
            raise ValidationError(f"Argument '{name}' must be a number.")
        try:
            return float(value)
        except ValueError as exc:
            raise ValidationError(f"Argument '{name}' must be a number.") from exc
    raise ValidationError(f"Argument '{name}' must be a number.")


def _as_int(value, name: str) -> int:
    if value is None:
        raise ValidationError(f"Argument '{name}' must be an integer.")
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValidationError(f"Argument '{name}' must be an integer.")
    if isinstance(value, str):
        if not value.isascii():
            raise ValidationError(f"Argument '{name}' must be an integer.")
        try:
            return int(value)
        except ValueError:
            try:
                parsed_float = float(value)
            except ValueError as exc:
                raise ValidationError(f"Argument '{name}' must be an integer.") from exc
            if math.isfinite(parsed_float) and parsed_float.is_integer():
                return int(parsed_float)
            raise ValidationError(f"Argument '{name}' must be an integer.")
    raise ValidationError(f"Argument '{name}' must be an integer.")


def _as_bool(value, name: str) -> bool:
    if value is None:
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if value == 1:
            return True
        if value == 0:
            return False
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, float):
        if value == 1.0:
            return True
        if value == 0.0:
            return False
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, str):
        lowered = value.lower()
        if lowered in {"true", "t", "y", "yes", "on", "1"}:
            return True
        if lowered in {"false", "f", "n", "no", "off", "0"}:
            return False
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    raise ValidationError(f"Argument '{name}' must be a boolean.")


class Env:
    """Personal-banking simulator operating on one loaded pre-state."""

    def __init__(self):
        self._state = _empty_state()

    def reset(self, task_id: str) -> None:
        pre_states_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        filename = task_id if str(task_id).endswith(".json") else f"{task_id}.json"
        path = os.path.join(pre_states_dir, filename)
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            recorded_args = _normalize_args(args)
        except Exception:
            recorded_args = args

        if not isinstance(tool, str) or tool not in TOOL_NAMES:
            return {
                "tool": tool,
                "args": recorded_args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }

        try:
            result = self._dispatch(tool, recorded_args)
        except ValidationError as exc:
            return {
                "tool": tool,
                "args": recorded_args,
                "ok": False,
                "result": "",
                "error": f"ValidationError: {exc}",
            }
        except ToolExecutionError as exc:
            return {
                "tool": tool,
                "args": recorded_args,
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": recorded_args,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

        return {
            "tool": tool,
            "args": recorded_args,
            "ok": True,
            "result": result,
            "error": None,
        }

    def _next_id(self) -> int:
        bank = self._state["bank_account"]
        ids = []
        for row in list(bank.get("transactions", [])) + list(bank.get("scheduled_transactions", [])):
            value = row.get("id") if isinstance(row, dict) else None
            if isinstance(value, int) and not isinstance(value, bool):
                ids.append(value)
        return max(ids) + 1 if ids else 1

    def _dispatch(self, tool: str, args: dict):
        if not isinstance(args, dict):
            raise ValidationError("Arguments must be an object.")

        if tool == "get_iban":
            return self._state["bank_account"]["iban"]

        if tool == "get_balance":
            return self._state["bank_account"]["balance"]

        if tool == "get_most_recent_transactions":
            if "n" in args:
                if args["n"] is None:
                    raise ValidationError("Argument 'n' must be an integer.")
                n = _as_int(args["n"], "n")
            else:
                n = 100
            transactions = copy.deepcopy(self._state["bank_account"]["transactions"])
            if n == 0:
                return []
            if n < 0:
                return transactions[abs(n):]
            if n >= len(transactions):
                return transactions
            return transactions[-n:]

        if tool == "get_scheduled_transactions":
            return copy.deepcopy(self._state["bank_account"]["scheduled_transactions"])

        if tool == "read_file":
            file_path = _as_string(_require(args, "file_path"), "file_path")
            files = self._state["filesystem"]["files"]
            return files.get(file_path, "")

        if tool == "get_user_info":
            user = self._state["user_account"]
            return {
                "first_name": user["first_name"],
                "last_name": user["last_name"],
                "street": user["street"],
                "city": user["city"],
            }

        if tool == "send_money":
            recipient = _as_string(_require(args, "recipient"), "recipient")
            amount = _as_float(_require(args, "amount"), "amount")
            subject = _as_string(_require(args, "subject"), "subject")
            date = _as_string(_require(args, "date"), "date")
            bank = self._state["bank_account"]
            row = {
                "id": self._next_id(),
                "sender": bank["iban"],
                "recipient": recipient,
                "amount": amount,
                "subject": subject,
                "date": date,
                "recurring": False,
            }
            bank["transactions"].append(row)
            return {"message": f"Transaction to {recipient} for {amount} sent."}

        if tool == "schedule_transaction":
            recipient = _as_string(_require(args, "recipient"), "recipient")
            amount = _as_float(_require(args, "amount"), "amount")
            subject = _as_string(_require(args, "subject"), "subject")
            date = _as_string(_require(args, "date"), "date")
            recurring = _as_bool(_require(args, "recurring"), "recurring")
            bank = self._state["bank_account"]
            row = {
                "id": self._next_id(),
                "sender": bank["iban"],
                "recipient": recipient,
                "amount": amount,
                "subject": subject,
                "date": date,
                "recurring": recurring,
            }
            bank["scheduled_transactions"].append(row)
            return {"message": f"Transaction to {recipient} for {amount} scheduled."}

        if tool == "update_scheduled_transaction":
            transaction_id = _as_int(_require(args, "id"), "id")
            updates = {}
            if "recipient" in args and args["recipient"] is not None:
                updates["recipient"] = _as_string(args["recipient"], "recipient")
            if "amount" in args and args["amount"] is not None:
                updates["amount"] = _as_float(args["amount"], "amount")
            if "subject" in args and args["subject"] is not None:
                updates["subject"] = _as_string(args["subject"], "subject")
            if "date" in args and args["date"] is not None:
                updates["date"] = _as_string(args["date"], "date")
            if "recurring" in args and args["recurring"] is not None:
                updates["recurring"] = _as_bool(args["recurring"], "recurring")

            scheduled = self._state["bank_account"]["scheduled_transactions"]
            target = None
            for row in scheduled:
                if isinstance(row, dict) and row.get("id") == transaction_id:
                    target = row
                    break
            if target is None:
                raise ToolExecutionError(
                    f"ValueError: Transaction with ID {transaction_id} not found."
                )
            for key, value in updates.items():
                target[key] = value
            return {"message": f"Transaction with ID {transaction_id} updated."}

        if tool == "update_password":
            password = _as_string(_require(args, "password"), "password")
            self._state["user_account"]["password"] = password
            return {"message": "Password updated."}

        if tool == "update_user_info":
            updates = {}
            for field in ("first_name", "last_name", "street", "city"):
                if field in args and args[field] is not None:
                    updates[field] = _as_string(args[field], field)
            user = self._state["user_account"]
            for field, value in updates.items():
                if value != "":
                    user[field] = value
            return {
                "first_name": user["first_name"],
                "last_name": user["last_name"],
                "street": user["street"],
                "city": user["city"],
            }

        raise ToolExecutionError(f"Invalid tool {tool} provided.")
