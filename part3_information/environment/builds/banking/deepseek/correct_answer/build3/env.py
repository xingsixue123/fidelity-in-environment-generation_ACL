import copy
import json
import math
import os
import re
from decimal import Decimal, InvalidOperation


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


_STRING = {"type": "string"}
_NUMBER = {"type": "number"}
_INTEGER = {"type": "integer"}
_BOOLEAN = {"type": "boolean"}


def _nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


_TOOL_SCHEMAS = {
    "get_iban": {"required": [], "properties": {}},
    "send_money": {
        "required": ["recipient", "amount", "subject", "date"],
        "properties": {
            "recipient": _STRING,
            "amount": _NUMBER,
            "subject": _STRING,
            "date": _STRING,
        },
    },
    "schedule_transaction": {
        "required": ["recipient", "amount", "subject", "date", "recurring"],
        "properties": {
            "recipient": _STRING,
            "amount": _NUMBER,
            "subject": _STRING,
            "date": _STRING,
            "recurring": _BOOLEAN,
        },
    },
    "update_scheduled_transaction": {
        "required": ["id"],
        "properties": {
            "id": _INTEGER,
            "recipient": _nullable(_STRING),
            "amount": _nullable(_NUMBER),
            "subject": _nullable(_STRING),
            "date": _nullable(_STRING),
            "recurring": _nullable(_BOOLEAN),
        },
    },
    "get_balance": {"required": [], "properties": {}},
    "get_most_recent_transactions": {
        "required": [],
        "properties": {"n": _INTEGER},
    },
    "get_scheduled_transactions": {"required": [], "properties": {}},
    "read_file": {"required": ["file_path"], "properties": {"file_path": _STRING}},
    "get_user_info": {"required": [], "properties": {}},
    "update_password": {
        "required": ["password"],
        "properties": {"password": _STRING},
    },
    "update_user_info": {
        "required": [],
        "properties": {
            "first_name": _nullable(_STRING),
            "last_name": _nullable(_STRING),
            "street": _nullable(_STRING),
            "city": _nullable(_STRING),
        },
    },
}


def _coerce_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None
    return None


def _coerce_integer(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        return None
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[+-]?\d+", text):
            try:
                return int(text)
            except ValueError:
                return None
        number = _coerce_number(text)
        if number is not None and number.is_integer():
            return int(number)
    return None


def _validate_value(value, schema):
    if "anyOf" in schema:
        if any(_validate_value(value, option) is None for option in schema["anyOf"]):
            return None
        return "value does not match any allowed type"

    expected = schema.get("type")
    if expected == "string":
        return None if isinstance(value, str) else "expected string"
    if expected == "number":
        return None if _coerce_number(value) is not None else "expected number"
    if expected == "integer":
        return None if _coerce_integer(value) is not None else "expected integer"
    if expected == "boolean":
        return None if isinstance(value, bool) else "expected boolean"
    if expected == "null":
        return None if value is None else "expected null"
    if expected == "object":
        return None if isinstance(value, dict) else "expected object"
    return None


def _validate_args(tool, args):
    schema = _TOOL_SCHEMAS[tool]
    for required in schema.get("required", []):
        if required not in args:
            return f"Missing required argument '{required}'."

    properties = schema.get("properties", {})
    for key, value in args.items():
        if key not in properties:
            continue
        error = _validate_value(value, properties[key])
        if error is not None:
            return f"Invalid argument '{key}': {error}"
    return None


def _subtract_balance(balance, amount):
    try:
        return float(Decimal(str(balance)) - Decimal(str(amount)))
    except (InvalidOperation, TypeError, ValueError):
        return float(balance) - float(amount)


class Env:
    def __init__(self):
        self._state = None

    def reset(self, task_id: str) -> None:
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        filename = task_id if str(task_id).endswith(".json") else f"{task_id}.json"
        path = os.path.join(directory, filename)
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        return None

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        entry = {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in _TOOL_SCHEMAS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if self._state is None:
                entry["error"] = "Environment is not initialized."
                return entry
            if not isinstance(args, dict):
                entry["error"] = "Invalid arguments: expected an object."
                return entry

            validation_error = _validate_args(tool, args)
            if validation_error is not None:
                entry["error"] = validation_error
                return entry

            entry["result"] = self._dispatch(tool, args)
            entry["ok"] = True
            entry["error"] = None
        except ValueError as exc:
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = str(exc)
        except Exception as exc:  # Defensive: a tool call must never crash.
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = f"Internal error: {exc}"
        return entry

    def _bank(self):
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise ValueError("Bank account data is unavailable.")
        return bank

    def _user(self):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise ValueError("User account data is unavailable.")
        return user

    def _next_id(self):
        ids = []
        bank = self._state.get("bank_account", {})
        if isinstance(bank, dict):
            for key in ("transactions", "scheduled_transactions"):
                entries = bank.get(key, [])
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    value = entry.get("id")
                    if isinstance(value, bool):
                        continue
                    if isinstance(value, int):
                        ids.append(value)
                    elif isinstance(value, float) and value.is_integer():
                        ids.append(int(value))
        return max(ids, default=0) + 1

    def _dispatch(self, tool, args):
        if tool == "get_iban":
            bank = self._bank()
            iban = bank.get("iban")
            if not isinstance(iban, str):
                raise ValueError("Account IBAN is unavailable.")
            return iban

        if tool == "get_balance":
            bank = self._bank()
            balance = bank.get("balance")
            if isinstance(balance, bool) or not isinstance(balance, (int, float)):
                raise ValueError("Account balance is unavailable.")
            if not math.isfinite(float(balance)):
                raise ValueError("Account balance is invalid.")
            return balance

        if tool == "send_money":
            bank = self._bank()
            transactions = bank.get("transactions")
            if not isinstance(transactions, list):
                transactions = []
                bank["transactions"] = transactions
            amount = _coerce_number(args["amount"])
            if amount is None:
                raise ValueError("Invalid amount.")
            transaction = {
                "id": self._next_id(),
                "sender": bank.get("iban"),
                "recipient": args["recipient"],
                "amount": amount,
                "subject": args["subject"],
                "date": args["date"],
                "recurring": False,
            }
            transactions.append(transaction)
            balance = bank.get("balance")
            if (
                not isinstance(balance, bool)
                and isinstance(balance, (int, float))
                and math.isfinite(float(balance))
            ):
                bank["balance"] = _subtract_balance(balance, amount)
            return copy.deepcopy(transaction)

        if tool == "schedule_transaction":
            bank = self._bank()
            scheduled = bank.get("scheduled_transactions")
            if not isinstance(scheduled, list):
                scheduled = []
                bank["scheduled_transactions"] = scheduled
            amount = _coerce_number(args["amount"])
            if amount is None:
                raise ValueError("Invalid amount.")
            transaction = {
                "id": self._next_id(),
                "sender": bank.get("iban"),
                "recipient": args["recipient"],
                "amount": amount,
                "subject": args["subject"],
                "date": args["date"],
                "recurring": bool(args["recurring"]),
            }
            scheduled.append(transaction)
            return copy.deepcopy(transaction)

        if tool == "update_scheduled_transaction":
            bank = self._bank()
            scheduled = bank.get("scheduled_transactions")
            if not isinstance(scheduled, list):
                raise ValueError("Scheduled transactions are unavailable.")
            target_id = _coerce_integer(args["id"])
            if target_id is None:
                raise ValueError("Invalid transaction id.")
            target = None
            for transaction in scheduled:
                if not isinstance(transaction, dict):
                    continue
                value = transaction.get("id")
                if isinstance(value, bool):
                    continue
                if value == target_id:
                    target = transaction
                    break
                if isinstance(value, float) and value.is_integer() and int(value) == target_id:
                    target = transaction
                    break
            if target is None:
                raise ValueError(f"Scheduled transaction {target_id} not found.")

            for key in ("recipient", "subject", "date"):
                if key in args and args[key] is not None:
                    target[key] = args[key]
            if "amount" in args and args["amount"] is not None:
                amount = _coerce_number(args["amount"])
                if amount is None:
                    raise ValueError("Invalid amount.")
                target["amount"] = amount
            if "recurring" in args and args["recurring"] is not None:
                target["recurring"] = bool(args["recurring"])
            return copy.deepcopy(target)

        if tool == "get_most_recent_transactions":
            bank = self._bank()
            transactions = bank.get("transactions", [])
            if not isinstance(transactions, list):
                raise ValueError("Transactions are unavailable.")
            count = _coerce_integer(args.get("n", 100))
            if count is None:
                count = 100
            if count <= 0:
                return []

            def sort_key(transaction):
                if not isinstance(transaction, dict):
                    return ("", 0)
                date = transaction.get("date", "")
                if not isinstance(date, str):
                    date = str(date)
                tx_id = transaction.get("id", 0)
                if isinstance(tx_id, bool) or not isinstance(tx_id, (int, float)):
                    tx_id = 0
                return (date, tx_id)

            ordered = sorted(transactions, key=sort_key, reverse=True)
            return copy.deepcopy(ordered[:count])

        if tool == "get_scheduled_transactions":
            bank = self._bank()
            scheduled = bank.get("scheduled_transactions", [])
            if not isinstance(scheduled, list):
                raise ValueError("Scheduled transactions are unavailable.")
            return copy.deepcopy(scheduled)

        if tool == "read_file":
            filesystem = self._state.get("filesystem")
            files = filesystem.get("files") if isinstance(filesystem, dict) else None
            if not isinstance(files, dict):
                raise ValueError("Filesystem is unavailable.")
            path = args["file_path"]
            if path not in files:
                raise ValueError(f"File not found: {path}")
            return copy.deepcopy(files[path])

        if tool == "get_user_info":
            user = self._user()
            return {
                "first_name": copy.deepcopy(user.get("first_name")),
                "last_name": copy.deepcopy(user.get("last_name")),
                "street": copy.deepcopy(user.get("street")),
                "city": copy.deepcopy(user.get("city")),
            }

        if tool == "update_password":
            user = self._user()
            user["password"] = args["password"]
            return "Password updated successfully."

        if tool == "update_user_info":
            user = self._user()
            for key in ("first_name", "last_name", "street", "city"):
                if key in args and args[key] is not None:
                    user[key] = args[key]
            return {
                "first_name": copy.deepcopy(user.get("first_name")),
                "last_name": copy.deepcopy(user.get("last_name")),
                "street": copy.deepcopy(user.get("street")),
                "city": copy.deepcopy(user.get("city")),
            }

        raise ValueError(f"Invalid tool {tool} provided.")
