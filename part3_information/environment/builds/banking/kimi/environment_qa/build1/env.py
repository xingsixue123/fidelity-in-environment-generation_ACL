"""Deterministic simulator for the personal-banking tool contract."""

import ast
import copy
import json
import math
import os
import re


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class _ValidationError(Exception):
    pass


def _empty_state():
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


def _python_ascii_digits(value):
    # Python accepts non-ASCII decimal digits in numeric strings; the tool does not.
    return all(ord(char) < 128 for char in value)


def _as_float(value, name):
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        try:
            return float(value)
        except (OverflowError, ValueError):
            raise _ValidationError(f"{name} is not a valid number")
    if isinstance(value, str) and _python_ascii_digits(value):
        try:
            return float(value)
        except (ValueError, OverflowError):
            pass
    raise _ValidationError(f"{name} must be a number")


def _as_int(value, name):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise _ValidationError(f"{name} must be an integer")
    if isinstance(value, str) and _python_ascii_digits(value):
        stripped = value.strip().replace("_", "")
        if re.fullmatch(r"[+-]?(?:\d+\.0*|\.\d*0+)", stripped):
            try:
                number = float(stripped)
                if math.isfinite(number) and number.is_integer():
                    return int(number)
            except (ValueError, OverflowError):
                pass
        # Preserve arbitrary precision for integer literals.
        if re.fullmatch(r"[+-]?\d+", stripped):
            try:
                return int(stripped)
            except ValueError:
                pass
    raise _ValidationError(f"{name} must be an integer")


def _as_bool(value, name):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value == 0:
            return False
        if value == 1:
            return True
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "t", "y", "yes", "on", "1"}:
            return True
        if normalized in {"false", "f", "n", "no", "off", "0"}:
            return False
    raise _ValidationError(f"{name} must be a boolean")


def _as_string(value, name):
    if not isinstance(value, str):
        raise _ValidationError(f"{name} must be a string")
    return value


class Env:
    def __init__(self):
        self._state = _empty_state()

    def reset(self, task_id: str) -> None:
        valid_tasks = {f"UT{index}" for index in range(16)} | {f"IT{index}" for index in range(9)}
        if task_id not in valid_tasks:
            raise ValueError(f"Unknown task ID: {task_id}")
        directory = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        path = os.path.join(directory, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as source:
            loaded = json.load(source)
        self._state = copy.deepcopy(loaded)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        original_args = args
        try:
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
            if tool not in handlers:
                return {
                    "tool": tool,
                    "args": original_args,
                    "ok": False,
                    "result": "",
                    "error": f"Invalid tool {tool} provided.",
                }
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _ValidationError("arguments must be an object")
            call_args = dict(args)
            for name, value in list(call_args.items()):
                if isinstance(value, str):
                    try:
                        parsed = ast.literal_eval(value)
                    except (ValueError, SyntaxError):
                        continue
                    if isinstance(parsed, list):
                        call_args[name] = parsed
            result = handlers[tool](call_args)
            return {
                "tool": tool,
                "args": call_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except _ValidationError as exc:
            error = f"ValidationError: {exc}"
        except ValueError as exc:
            error = f"ValueError: {exc}"
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        echoed_args = locals().get("call_args", original_args)
        return {
            "tool": tool,
            "args": echoed_args,
            "ok": False,
            "result": "",
            "error": error,
        }

    @staticmethod
    def _required(args, name):
        if name not in args or args[name] is None:
            raise _ValidationError(f"missing required argument: {name}")
        return args[name]

    def _get_iban(self, args):
        return self._state["bank_account"]["iban"]

    def _get_balance(self, args):
        return self._state["bank_account"]["balance"]

    def _get_most_recent_transactions(self, args):
        count = _as_int(args.get("n", 100), "n") if args.get("n", 100) is not None else None
        if count is None:
            raise _ValidationError("n must be an integer")
        transactions = self._state["bank_account"]["transactions"]
        if count < 0:
            selected = transactions[abs(count):]
        elif count == 0:
            selected = []
        else:
            selected = transactions[-count:]
        return copy.deepcopy(selected)

    def _get_scheduled_transactions(self, args):
        return copy.deepcopy(self._state["bank_account"]["scheduled_transactions"])

    def _read_file(self, args):
        path = _as_string(self._required(args, "file_path"), "file_path")
        return self._state["filesystem"]["files"].get(path, "")

    def _get_user_info(self, args):
        account = self._state["user_account"]
        return {
            "first_name": account["first_name"],
            "last_name": account["last_name"],
            "street": account["street"],
            "city": account["city"],
        }

    def _next_id(self):
        account = self._state["bank_account"]
        ids = [row["id"] for row in account["transactions"] + account["scheduled_transactions"]]
        return max(ids, default=0) + 1

    def _new_record(self, args, recurring):
        return {
            "id": self._next_id(),
            "sender": self._state["bank_account"]["iban"],
            "recipient": _as_string(self._required(args, "recipient"), "recipient"),
            "amount": _as_float(self._required(args, "amount"), "amount"),
            "subject": _as_string(self._required(args, "subject"), "subject"),
            "date": _as_string(self._required(args, "date"), "date"),
            "recurring": recurring,
        }

    def _send_money(self, args):
        # Validate everything before appending, so conversion failures are atomic.
        record = self._new_record(args, False)
        self._state["bank_account"]["transactions"].append(record)
        return {
            "message": f"Transaction to {record['recipient']} for {record['amount']} sent."
        }

    def _schedule_transaction(self, args):
        recurring = _as_bool(self._required(args, "recurring"), "recurring")
        record = self._new_record(args, recurring)
        self._state["bank_account"]["scheduled_transactions"].append(record)
        return {
            "message": f"Transaction to {record['recipient']} for {record['amount']} scheduled."
        }

    def _update_scheduled_transaction(self, args):
        transaction_id = _as_int(self._required(args, "id"), "id")
        changes = {}
        for name in ("recipient", "subject", "date"):
            if name in args and args[name] is not None:
                changes[name] = _as_string(args[name], name)
        if "amount" in args and args["amount"] is not None:
            changes["amount"] = _as_float(args["amount"], "amount")
        if "recurring" in args and args["recurring"] is not None:
            changes["recurring"] = _as_bool(args["recurring"], "recurring")
        for row in self._state["bank_account"]["scheduled_transactions"]:
            if row["id"] == transaction_id:
                row.update(changes)
                return {"message": f"Transaction with ID {transaction_id} updated."}
        raise ValueError(f"Transaction with ID {transaction_id} not found.")

    def _update_password(self, args):
        password = _as_string(self._required(args, "password"), "password")
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _update_user_info(self, args):
        account = self._state["user_account"]
        changes = {}
        for name in ("first_name", "last_name", "street", "city"):
            if name in args and args[name] is not None:
                value = _as_string(args[name], name)
                if value != "":
                    changes[name] = value
        account.update(changes)
        return {
            "first_name": account["first_name"],
            "last_name": account["last_name"],
            "street": account["street"],
            "city": account["city"],
        }
