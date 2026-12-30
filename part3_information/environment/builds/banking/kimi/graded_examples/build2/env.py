"""Deterministic, in-memory implementation of the personal-banking tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from typing import Any


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
_TASK_ID = re.compile(r"^(?:UT(?:[0-9]|1[0-5])|IT[0-8])$")


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._ready = False

    def reset(self, task_id: str) -> None:
        self._ready = False
        self._state = {}
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            return
        directory = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        path = os.path.join(directory, task_id + ".json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._state = loaded
                self._ready = True
        except Exception:
            self._state = {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not self._ready:
                response["error"] = "Environment has not been reset with a valid task."
                return response
            if not isinstance(tool, str) or tool not in _TOOLS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if not isinstance(args, dict):
                response["error"] = "ValidationError: arguments must be an object."
                return response
            result = getattr(self, "_" + tool)(args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
            return response
        except _CallError as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc)
            return response
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"Tool call failed: {exc}"
            return response

    def state(self) -> dict:
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def _bank(self) -> dict[str, Any]:
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise _CallError("Bank account data is unavailable.")
        return bank

    def _get_iban(self, args: dict) -> str:
        iban = self._bank().get("iban")
        if not isinstance(iban, str):
            raise _CallError("IBAN is unavailable.")
        return iban

    def _get_balance(self, args: dict) -> int | float:
        balance = self._bank().get("balance")
        if not _is_number(balance):
            raise _CallError("Balance is unavailable.")
        return balance

    def _get_most_recent_transactions(self, args: dict) -> list:
        count = args.get("n", 100)
        _require_integer("n", count)
        transactions = self._bank().get("transactions")
        if not isinstance(transactions, list):
            raise _CallError("Transaction data is unavailable.")
        if count <= 0:
            return []
        return copy.deepcopy(transactions[-count:])

    def _get_scheduled_transactions(self, args: dict) -> list:
        transactions = self._bank().get("scheduled_transactions")
        if not isinstance(transactions, list):
            raise _CallError("Scheduled transaction data is unavailable.")
        return copy.deepcopy(transactions)

    def _read_file(self, args: dict) -> str:
        path = _required_string(args, "file_path")
        files = self._state.get("filesystem", {}).get("files", {})
        if not isinstance(files, dict):
            return ""
        contents = files.get(path, "")
        return contents if isinstance(contents, str) else ""

    def _get_user_info(self, args: dict) -> dict:
        account = self._state.get("user_account")
        if not isinstance(account, dict):
            raise _CallError("User information is unavailable.")
        return {
            key: copy.deepcopy(account.get(key, ""))
            for key in ("first_name", "last_name", "street", "city")
        }

    def _update_password(self, args: dict) -> dict:
        password = _required_string(args, "password")
        account = self._state.get("user_account")
        if not isinstance(account, dict):
            raise _CallError("User information is unavailable.")
        account["password"] = password
        return {"message": "Password updated."}

    def _update_user_info(self, args: dict) -> dict:
        account = self._state.get("user_account")
        if not isinstance(account, dict):
            raise _CallError("User information is unavailable.")
        updates: dict[str, str] = {}
        for key in ("first_name", "last_name", "street", "city"):
            value = args.get(key)
            if value is not None:
                if not isinstance(value, str):
                    raise _CallError(f"ValidationError: {key} must be a string or null.")
                updates[key] = value
        account.update(updates)
        return self._get_user_info({})

    def _send_money(self, args: dict) -> dict:
        recipient = _required_string(args, "recipient")
        amount = _required_number(args, "amount")
        subject = _required_string(args, "subject")
        date = _required_string(args, "date")
        transaction = self._new_transaction(recipient, amount, subject, date, False)
        self._bank().setdefault("transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _schedule_transaction(self, args: dict) -> dict:
        recipient = _required_string(args, "recipient")
        amount = _required_number(args, "amount")
        subject = _required_string(args, "subject")
        date = _required_string(args, "date")
        recurring = args.get("recurring")
        if not isinstance(recurring, bool):
            raise _CallError("ValidationError: recurring is required and must be a boolean.")
        transaction = self._new_transaction(recipient, amount, subject, date, recurring)
        self._bank().setdefault("scheduled_transactions", []).append(transaction)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _update_scheduled_transaction(self, args: dict) -> dict:
        if "id" not in args:
            raise _CallError("ValidationError: id is required.")
        identifier = args["id"]
        _require_integer("id", identifier)
        transactions = self._bank().get("scheduled_transactions")
        if not isinstance(transactions, list):
            raise _CallError("Scheduled transaction data is unavailable.")
        transaction = next(
            (item for item in transactions if isinstance(item, dict) and item.get("id") == identifier),
            None,
        )
        if transaction is None:
            raise _CallError(f"Scheduled transaction with ID {identifier} was not found.")
        updates: dict[str, Any] = {}
        for key in ("recipient", "subject", "date"):
            value = args.get(key)
            if value is not None:
                if not isinstance(value, str):
                    raise _CallError(f"ValidationError: {key} must be a string or null.")
                updates[key] = value
        if args.get("amount") is not None:
            updates["amount"] = _required_number(args, "amount")
        if args.get("recurring") is not None:
            if not isinstance(args["recurring"], bool):
                raise _CallError("ValidationError: recurring must be a boolean or null.")
            updates["recurring"] = args["recurring"]
        transaction.update(updates)
        return {"message": f"Transaction with ID {identifier} updated."}

    def _new_transaction(
        self, recipient: str, amount: float, subject: str, date: str, recurring: bool
    ) -> dict:
        bank = self._bank()
        identifiers = []
        for key in ("transactions", "scheduled_transactions"):
            values = bank.get(key, [])
            if isinstance(values, list):
                identifiers.extend(
                    item.get("id") for item in values
                    if isinstance(item, dict) and _is_integer(item.get("id"))
                )
        identifier = max(identifiers, default=0) + 1
        return {
            "id": identifier,
            "sender": self._get_iban({}),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }


class _CallError(Exception):
    pass


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _required_string(args: dict, key: str) -> str:
    if key not in args:
        raise _CallError(f"ValidationError: {key} is required.")
    value = args[key]
    if not isinstance(value, str):
        raise _CallError(f"ValidationError: {key} must be a string.")
    return value


def _required_number(args: dict, key: str) -> float:
    if key not in args:
        raise _CallError(f"ValidationError: {key} is required.")
    value = args[key]
    if not _is_number(value):
        raise _CallError(f"ValidationError: {key} must be a finite number.")
    return float(value)


def _require_integer(key: str, value: Any) -> None:
    if not _is_integer(value):
        raise _CallError(f"ValidationError: {key} must be an integer.")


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
