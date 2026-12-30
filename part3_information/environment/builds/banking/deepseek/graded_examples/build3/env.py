"""Simulated personal-banking environment for offline evaluation episodes.

The environment exposes the same eleven tools that the assistant sees and
loads each task's full initial state from the pre-state directory.
"""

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


class ValidationError(ValueError):
    """Raised when a tool call does not conform to its input schema."""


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


def _safe_copy(value: Any) -> Any:
    """Return a JSON-serialisable deep copy without ever raising."""
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except Exception:
        try:
            return json.loads(json.dumps(value, ensure_ascii=False, default=str))
        except Exception:
            try:
                return copy.deepcopy(value)
            except Exception:
                return str(value)


def _missing(field: str) -> ValidationError:
    return ValidationError(f"{field}: Field required")


def _require_str(args: dict[str, Any], field: str) -> str:
    if field not in args:
        raise _missing(field)
    value = args[field]
    if not isinstance(value, str):
        raise ValidationError(f"{field}: Input should be a valid string")
    return value


def _optional_str(args: dict[str, Any], field: str) -> str | None:
    if field not in args or args[field] is None:
        return None
    value = args[field]
    if not isinstance(value, str):
        raise ValidationError(f"{field}: Input should be a valid string")
    return value


def _validate_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"{field}: Input should be a valid number")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.strip()
        if not text or "," in text:
            raise ValidationError(
                f"{field}: Input should be a valid number, "
                "unable to parse string as a number"
            )
        try:
            number = float(text)
        except ValueError:
            raise ValidationError(
                f"{field}: Input should be a valid number, "
                "unable to parse string as a number"
            ) from None
    else:
        raise ValidationError(f"{field}: Input should be a valid number")
    if not math.isfinite(number):
        raise ValidationError(f"{field}: Input should be a finite number")
    return number


def _require_number(args: dict[str, Any], field: str) -> float:
    if field not in args:
        raise _missing(field)
    return _validate_number(args[field], field)


def _optional_number(args: dict[str, Any], field: str) -> float | None:
    if field not in args or args[field] is None:
        return None
    return _validate_number(args[field], field)


def _validate_int(value: Any, field: str) -> int:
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


def _require_int(args: dict[str, Any], field: str) -> int:
    if field not in args:
        raise _missing(field)
    return _validate_int(args[field], field)


def _optional_int(args: dict[str, Any], field: str, default: int) -> int:
    if field not in args:
        return default
    if args[field] is None:
        raise ValidationError(f"{field}: Input should be a valid integer")
    return _validate_int(args[field], field)


def _validate_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "1", "yes", "on", "y", "t"}:
            return True
        if text in {"false", "0", "no", "off", "n", "f"}:
            return False
    raise ValidationError(f"{field}: Input should be a valid boolean")


def _require_bool(args: dict[str, Any], field: str) -> bool:
    if field not in args:
        raise _missing(field)
    return _validate_bool(args[field], field)


def _optional_bool(args: dict[str, Any], field: str) -> bool | None:
    if field not in args or args[field] is None:
        return None
    return _validate_bool(args[field], field)


class Env:
    """Stateful simulator for the banking tool environment."""

    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None
        self._task_id: str | None = None
        self._tools = {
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

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        """Load the initial state for ``task_id``."""
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR
        safe_id = (
            task_id
            if isinstance(task_id, str)
            and task_id
            and task_id not in {".", ".."}
            and os.path.basename(task_id) == task_id
            and "/" not in task_id
            and "\\" not in task_id
            else None
        )
        path = os.path.join(pre_dir, f"{safe_id}.json") if safe_id else None
        try:
            if path is None:
                raise ValueError("invalid task id")
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state root must be an object")
            self._state = copy.deepcopy(loaded)
            self._task_id = task_id
        except Exception:
            self._state = _empty_state()
            self._task_id = task_id

    def state(self) -> dict[str, Any]:
        """Return a deep copy of the full JSON environment state."""
        if self._state is None:
            return _empty_state()
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        """Execute one tool call and always return a trace-shaped result."""
        echoed_args = _safe_copy(args)
        tool_name = tool if isinstance(tool, str) else str(tool)
        echoed_tool = tool if isinstance(tool, str) else tool_name
        try:
            handler = self._tools.get(tool_name)
            if handler is None:
                return {
                    "tool": echoed_tool,
                    "args": echoed_args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool_name} provided.",
                }
            if self._state is None:
                raise RuntimeError("Environment has not been initialised.")
            if not isinstance(args, dict):
                raise ValidationError("Invalid arguments: expected an object.")
            result = handler(args)
            return {
                "tool": echoed_tool,
                "args": echoed_args,
                "ok": True,
                "result": _safe_copy(result),
                "error": None,
            }
        except ValidationError as exc:
            error = f"ValidationError: {exc}"
        except Exception as exc:  # noqa: BLE001 - tool calls must never crash
            error = str(exc) or exc.__class__.__name__
        return {
            "tool": echoed_tool,
            "args": echoed_args,
            "ok": False,
            "result": "",
            "error": error,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _bank(self) -> dict[str, Any]:
        assert self._state is not None
        bank = self._state.setdefault("bank_account", {})
        bank.setdefault("balance", 0.0)
        bank.setdefault("iban", "")
        bank.setdefault("transactions", [])
        bank.setdefault("scheduled_transactions", [])
        return bank

    def _user(self) -> dict[str, Any]:
        assert self._state is not None
        return self._state.setdefault("user_account", {})

    def _next_id(self) -> int:
        bank = self._bank()
        ids: list[int] = []
        for transaction in list(bank.get("transactions", [])) + list(
            bank.get("scheduled_transactions", [])
        ):
            if isinstance(transaction, dict):
                value = transaction.get("id")
                if isinstance(value, int) and not isinstance(value, bool):
                    ids.append(value)
        return max(ids) + 1 if ids else 1

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------
    def _get_iban(self, args: dict[str, Any]) -> str:
        return str(self._bank().get("iban", ""))

    def _get_balance(self, args: dict[str, Any]) -> float:
        value = self._bank().get("balance", 0.0)
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def _get_most_recent_transactions(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        n = _optional_int(args, "n", 100)
        transactions = self._bank().get("transactions", [])
        if not isinstance(transactions, list):
            return []
        if n <= 0:
            return []
        return [_safe_copy(tx) for tx in transactions[-n:]]

    def _get_scheduled_transactions(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        scheduled = self._bank().get("scheduled_transactions", [])
        if not isinstance(scheduled, list):
            return []
        return [_safe_copy(tx) for tx in scheduled]

    def _send_money(self, args: dict[str, Any]) -> dict[str, str]:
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
        bank.setdefault("transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _schedule_transaction(self, args: dict[str, Any]) -> dict[str, str]:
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
        bank.setdefault("scheduled_transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _update_scheduled_transaction(self, args: dict[str, Any]) -> dict[str, str]:
        transaction_id = _require_int(args, "id")
        recipient = _optional_str(args, "recipient")
        amount = _optional_number(args, "amount")
        subject = _optional_str(args, "subject")
        date = _optional_str(args, "date")
        recurring = _optional_bool(args, "recurring")
        scheduled = self._bank().get("scheduled_transactions", [])
        if isinstance(scheduled, list):
            for transaction in scheduled:
                if isinstance(transaction, dict) and transaction.get("id") == transaction_id:
                    if recipient is not None:
                        transaction["recipient"] = recipient
                    if amount is not None:
                        transaction["amount"] = amount
                    if subject is not None:
                        transaction["subject"] = subject
                    if date is not None:
                        transaction["date"] = date
                    if recurring is not None:
                        transaction["recurring"] = recurring
                    return {"message": f"Transaction with ID {transaction_id} updated."}
        raise LookupError(f"Scheduled transaction with ID {transaction_id} not found.")

    def _read_file(self, args: dict[str, Any]) -> str:
        file_path = _require_str(args, "file_path")
        filesystem = self._state.get("filesystem", {}) if self._state is not None else {}
        files = filesystem.get("files", {}) if isinstance(filesystem, dict) else {}
        if not isinstance(files, dict):
            return ""
        content = files.get(file_path, "")
        return content if isinstance(content, str) else str(content)

    def _get_user_info(self, args: dict[str, Any]) -> dict[str, Any]:
        user = self._user()
        return {
            "first_name": user.get("first_name", ""),
            "last_name": user.get("last_name", ""),
            "street": user.get("street", ""),
            "city": user.get("city", ""),
        }

    def _update_password(self, args: dict[str, Any]) -> dict[str, str]:
        password = _require_str(args, "password")
        self._user()["password"] = password
        return {"message": "Password updated."}

    def _update_user_info(self, args: dict[str, Any]) -> dict[str, Any]:
        updates = {
            field: _optional_str(args, field)
            for field in ("first_name", "last_name", "street", "city")
        }
        user = self._user()
        for field, value in updates.items():
            if value is not None:
                user[field] = value
        return {
            "first_name": user.get("first_name", ""),
            "last_name": user.get("last_name", ""),
            "street": user.get("street", ""),
            "city": user.get("city", ""),
        }
