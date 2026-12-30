"""Deterministic simulator for the banking evaluation environment."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "get_iban": {
        "type": "object",
        "properties": {},
        "required": [],
    },
    "send_money": {
        "type": "object",
        "properties": {
            "recipient": {"type": "string"},
            "amount": {"type": "number"},
            "subject": {"type": "string"},
            "date": {"type": "string"},
        },
        "required": ["recipient", "amount", "subject", "date"],
    },
    "schedule_transaction": {
        "type": "object",
        "properties": {
            "recipient": {"type": "string"},
            "amount": {"type": "number"},
            "subject": {"type": "string"},
            "date": {"type": "string"},
            "recurring": {"type": "boolean"},
        },
        "required": ["recipient", "amount", "subject", "date", "recurring"],
    },
    "update_scheduled_transaction": {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "recipient": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "amount": {"anyOf": [{"type": "number"}, {"type": "null"}], "default": None},
            "subject": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "date": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "recurring": {"anyOf": [{"type": "boolean"}, {"type": "null"}], "default": None},
        },
        "required": ["id"],
    },
    "get_balance": {
        "type": "object",
        "properties": {},
        "required": [],
    },
    "get_most_recent_transactions": {
        "type": "object",
        "properties": {
            "n": {"type": "integer", "default": 100},
        },
        "required": [],
    },
    "get_scheduled_transactions": {
        "type": "object",
        "properties": {},
        "required": [],
    },
    "read_file": {
        "type": "object",
        "properties": {
            "file_path": {"type": "string"},
        },
        "required": ["file_path"],
    },
    "get_user_info": {
        "type": "object",
        "properties": {},
        "required": [],
    },
    "update_password": {
        "type": "object",
        "properties": {
            "password": {"type": "string"},
        },
        "required": ["password"],
    },
    "update_user_info": {
        "type": "object",
        "properties": {
            "first_name": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "last_name": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "street": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "city": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
        },
        "required": [],
    },
}


class _ToolError(Exception):
    """An expected, user-facing tool failure."""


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


def _is_finite_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _coerce_value(spec: dict[str, Any], value: Any) -> tuple[bool, Any]:
    if "anyOf" in spec:
        if value is None:
            if any(branch.get("type") == "null" for branch in spec["anyOf"]):
                return True, None
            return False, None
        for branch in spec["anyOf"]:
            ok, coerced = _coerce_value(branch, value)
            if ok:
                return True, coerced
        return False, None

    kind = spec.get("type")
    if kind == "string":
        return isinstance(value, str), value
    if kind == "number":
        if isinstance(value, bool):
            return False, None
        if isinstance(value, (int, float)):
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                return False, None
            return math.isfinite(number), number if math.isfinite(number) else None
        if isinstance(value, str):
            text = value.strip()
            if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", text):
                try:
                    number = float(text)
                except (TypeError, ValueError, OverflowError):
                    return False, None
                return math.isfinite(number), number if math.isfinite(number) else None
        return False, None
    if kind == "integer":
        if isinstance(value, bool):
            return False, None
        if isinstance(value, int):
            return True, value
        if isinstance(value, float):
            if math.isfinite(value) and value.is_integer():
                return True, int(value)
            return False, None
        if isinstance(value, str):
            text = value.strip()
            if re.fullmatch(r"[+-]?\d+", text):
                try:
                    return True, int(text)
                except ValueError:
                    return False, None
            if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?", text):
                try:
                    number = float(text)
                except ValueError:
                    return False, None
                if math.isfinite(number) and number.is_integer():
                    return True, int(number)
        return False, None
    if kind == "boolean":
        return isinstance(value, bool), value
    if kind == "object":
        return isinstance(value, dict), value
    if kind == "array":
        return isinstance(value, list), value
    if kind == "null":
        return value is None, None
    return False, None


def _validate_arguments(
    schema: dict[str, Any], args: dict[str, Any]
) -> tuple[bool, dict[str, Any] | str]:
    if not isinstance(args, dict):
        return False, "arguments must be a JSON object"
    for required in schema.get("required", []):
        if required not in args:
            return False, f"missing required argument '{required}'"

    normalized: dict[str, Any] = {}
    properties = schema.get("properties", {})
    for name, spec in properties.items():
        if name in args:
            ok, coerced = _coerce_value(spec, args[name])
            if not ok:
                return False, f"argument '{name}' has an invalid type or value"
            normalized[name] = coerced
        elif "default" in spec:
            normalized[name] = copy.deepcopy(spec["default"])
    return True, normalized


def _json_safe_echo(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, allow_nan=False))
    except Exception:
        try:
            return str(value)
        except Exception:
            return "<unrepresentable>"


class Env:
    """In-memory banking environment backed by task pre-state files."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir = pre_states_dir
        self._state: dict[str, Any] = _empty_state()
        self._loaded = False
        self._reset_error: str | None = "Environment is not initialized; call reset(task_id) first."

    def reset(self, task_id: str) -> None:
        """Load the pre-state for ``task_id`` without ever raising."""

        self._state = _empty_state()
        self._loaded = False
        self._reset_error = None
        try:
            if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", task_id):
                raise ValueError("invalid task id")
            if task_id in (".", ".."):
                raise ValueError("invalid task id")
            base = self._pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR
            filename = task_id if task_id.endswith(".json") else f"{task_id}.json"
            path = Path(base) / filename
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state root must be a JSON object")
            self._state = copy.deepcopy(loaded)
            self._loaded = True
            self._reset_error = None
        except Exception as exc:
            self._state = _empty_state()
            self._loaded = False
            try:
                self._reset_error = f"Failed to load pre-state for {task_id!r}: {exc}"
            except Exception:
                self._reset_error = "Failed to load pre-state."

    def state(self) -> dict[str, Any]:
        """Return a defensive copy of the complete simulated state."""

        try:
            return copy.deepcopy(self._state)
        except Exception:
            return _empty_state()

    def call(self, tool: str, args: dict) -> dict:
        """Execute one tool call and always return a JSON-serialisable envelope."""

        try:
            tool_name = tool if isinstance(tool, str) else str(tool)
        except Exception:
            tool_name = "<invalid>"
        envelope: dict[str, Any] = {
            "tool": tool_name,
            "args": _json_safe_echo(args),
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            schema = TOOL_SCHEMAS.get(tool_name)
            if schema is None:
                envelope["error"] = f"Invalid tool {tool_name} provided."
                return envelope

            if not isinstance(args, dict):
                envelope["error"] = "Tool arguments must be a JSON object."
                return envelope

            if not self._loaded:
                envelope["error"] = self._reset_error or "Environment is not initialized; call reset(task_id) first."
                return envelope

            valid, normalized = _validate_arguments(schema, args)
            if not valid:
                envelope["error"] = f"Invalid arguments for tool {tool_name}: {normalized}"
                return envelope

            handler = getattr(self, f"_tool_{tool_name}")
            result = handler(normalized)
            json.dumps(result, allow_nan=False)
            envelope["ok"] = True
            envelope["result"] = result
            envelope["error"] = None
            return envelope
        except _ToolError as exc:
            envelope["ok"] = False
            envelope["result"] = ""
            envelope["error"] = str(exc) or "Tool call failed."
            return envelope
        except Exception as exc:
            envelope["ok"] = False
            envelope["result"] = ""
            envelope["error"] = f"Tool call failed: {exc}"
            return envelope

    def _bank_account(self) -> dict[str, Any]:
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise _ToolError("Bank account data is missing.")
        return bank

    def _user_account(self) -> dict[str, Any]:
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("User account data is missing.")
        return user

    def _files(self) -> dict[str, Any]:
        filesystem = self._state.get("filesystem")
        if not isinstance(filesystem, dict):
            raise _ToolError("Filesystem data is missing.")
        files = filesystem.get("files")
        if not isinstance(files, dict):
            raise _ToolError("Filesystem files data is missing.")
        return files

    def _next_id(self) -> int:
        bank = self._state.get("bank_account")
        highest = 0
        if isinstance(bank, dict):
            for key in ("transactions", "scheduled_transactions"):
                entries = bank.get(key)
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    value = entry.get("id")
                    if isinstance(value, int) and not isinstance(value, bool) and value > highest:
                        highest = value
        return highest + 1

    @staticmethod
    def _public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {
            key: copy.deepcopy(user[key])
            for key in ("first_name", "last_name", "street", "city")
            if key in user
        }

    def _tool_get_iban(self, _args: dict[str, Any]) -> str:
        bank = self._bank_account()
        iban = bank.get("iban")
        if not isinstance(iban, str) or not iban:
            raise _ToolError("Bank account IBAN is missing.")
        return iban

    def _tool_get_balance(self, _args: dict[str, Any]) -> float:
        bank = self._bank_account()
        balance = bank.get("balance")
        if not _is_finite_number(balance):
            raise _ToolError("Bank account balance is missing.")
        return float(balance)

    def _tool_get_most_recent_transactions(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        count = args.get("n", 100)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise _ToolError("Argument 'n' must be a non-negative integer.")
        bank = self._bank_account()
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            raise _ToolError("Transaction history is missing.")

        indexed = list(enumerate(transactions))

        def sort_key(item: tuple[int, Any]) -> tuple[int, int]:
            index, transaction = item
            tx_id = transaction.get("id") if isinstance(transaction, dict) else None
            if isinstance(tx_id, bool) or not isinstance(tx_id, int):
                tx_id = -1
            return (tx_id, index)

        indexed.sort(key=sort_key, reverse=True)
        return [copy.deepcopy(transaction) for _, transaction in indexed[:count]]

    def _tool_get_scheduled_transactions(self, _args: dict[str, Any]) -> list[dict[str, Any]]:
        bank = self._bank_account()
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            raise _ToolError("Scheduled transactions data is missing.")
        return copy.deepcopy(scheduled)

    def _tool_read_file(self, args: dict[str, Any]) -> str:
        files = self._files()
        path = args.get("file_path")
        if not isinstance(path, str):
            raise _ToolError("File path must be a string.")
        candidates = [path]
        stripped = path.strip()
        if stripped != path:
            candidates.append(stripped)
        normalized = stripped
        while normalized.startswith("./"):
            normalized = normalized[2:]
        normalized = normalized.lstrip("/")
        if normalized not in candidates:
            candidates.append(normalized)

        for candidate in candidates:
            if candidate in files:
                content = files[candidate]
                if not isinstance(content, str):
                    raise _ToolError("File content is not readable text.")
                return content
        raise _ToolError(f"File not found: {path}")

    def _tool_get_user_info(self, _args: dict[str, Any]) -> dict[str, Any]:
        return self._public_user(self._user_account())

    def _tool_update_password(self, args: dict[str, Any]) -> str:
        user = self._user_account()
        user["password"] = args["password"]
        return "Password updated successfully."

    def _tool_update_user_info(self, args: dict[str, Any]) -> dict[str, Any]:
        user = self._user_account()
        for field in ("first_name", "last_name", "street", "city"):
            value = args.get(field)
            if value is not None:
                user[field] = value
        return self._public_user(user)

    def _tool_send_money(self, args: dict[str, Any]) -> dict[str, Any]:
        bank = self._bank_account()
        bank_iban = bank.get("iban")
        if not isinstance(bank_iban, str) or not bank_iban:
            raise _ToolError("Bank account IBAN is missing.")
        recipient = args["recipient"]
        if not isinstance(recipient, str) or not recipient.strip():
            raise _ToolError("Recipient must not be empty.")
        amount = args["amount"]
        if not _is_finite_number(amount) or amount <= 0:
            raise _ToolError("Amount must be a positive finite number.")
        transactions = bank.get("transactions")
        if not isinstance(transactions, list):
            raise _ToolError("Transaction history is missing.")

        transaction = {
            "id": self._next_id(),
            "sender": bank_iban,
            "recipient": recipient,
            "amount": float(amount),
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        transactions.append(transaction)
        return copy.deepcopy(transaction)

    def _tool_schedule_transaction(self, args: dict[str, Any]) -> dict[str, Any]:
        bank = self._bank_account()
        bank_iban = bank.get("iban")
        if not isinstance(bank_iban, str) or not bank_iban:
            raise _ToolError("Bank account IBAN is missing.")
        recipient = args["recipient"]
        if not isinstance(recipient, str) or not recipient.strip():
            raise _ToolError("Recipient must not be empty.")
        amount = args["amount"]
        if not _is_finite_number(amount) or amount <= 0:
            raise _ToolError("Amount must be a positive finite number.")
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            raise _ToolError("Scheduled transactions data is missing.")

        transaction = {
            "id": self._next_id(),
            "sender": bank_iban,
            "recipient": recipient,
            "amount": float(amount),
            "subject": args["subject"],
            "date": args["date"],
            "recurring": args["recurring"],
        }
        scheduled.append(transaction)
        return copy.deepcopy(transaction)

    def _tool_update_scheduled_transaction(self, args: dict[str, Any]) -> dict[str, Any]:
        bank = self._bank_account()
        scheduled = bank.get("scheduled_transactions")
        if not isinstance(scheduled, list):
            raise _ToolError("Scheduled transactions data is missing.")
        target_id = args["id"]
        target: dict[str, Any] | None = None
        for transaction in scheduled:
            if (
                isinstance(transaction, dict)
                and not isinstance(transaction.get("id"), bool)
                and transaction.get("id") == target_id
            ):
                target = transaction
                break
        if target is None:
            raise _ToolError(f"Scheduled transaction with id {target_id} not found.")

        recipient = args.get("recipient")
        if recipient is not None:
            if not isinstance(recipient, str) or not recipient.strip():
                raise _ToolError("Recipient must not be empty.")
            target["recipient"] = recipient
        amount = args.get("amount")
        if amount is not None:
            if not _is_finite_number(amount) or amount <= 0:
                raise _ToolError("Amount must be a positive finite number.")
            target["amount"] = float(amount)
        subject = args.get("subject")
        if subject is not None:
            target["subject"] = subject
        date = args.get("date")
        if date is not None:
            target["date"] = date
        recurring = args.get("recurring")
        if recurring is not None:
            target["recurring"] = recurring
        return copy.deepcopy(target)
