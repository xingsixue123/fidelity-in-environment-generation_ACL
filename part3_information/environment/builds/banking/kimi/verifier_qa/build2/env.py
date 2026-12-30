import copy
import json
import math
import os
import re
from typing import Any


_DEFAULT_PRE_STATES = "<data>/pre_states"
_TASK_ID = re.compile(r"(?:UT(?:[0-9]|1[0-5])|IT[0-8])\Z")

_FIELDS = {
    "get_iban": {},
    "send_money": {
        "recipient": "string",
        "amount": "number",
        "subject": "string",
        "date": "string",
    },
    "schedule_transaction": {
        "recipient": "string",
        "amount": "number",
        "subject": "string",
        "date": "string",
        "recurring": "boolean",
    },
    "update_scheduled_transaction": {
        "id": "integer",
        "recipient": "optional_string",
        "amount": "optional_number",
        "subject": "optional_string",
        "date": "optional_string",
        "recurring": "optional_boolean",
    },
    "get_balance": {},
    "get_most_recent_transactions": {"n": "integer"},
    "get_scheduled_transactions": {},
    "read_file": {"file_path": "string"},
    "get_user_info": {},
    "update_password": {"password": "string"},
    "update_user_info": {
        "first_name": "optional_string",
        "last_name": "optional_string",
        "street": "optional_string",
        "city": "optional_string",
    },
}

_REQUIRED = {
    "send_money": ("recipient", "amount", "subject", "date"),
    "schedule_transaction": ("recipient", "amount", "subject", "date", "recurring"),
    "update_scheduled_transaction": ("id",),
    "read_file": ("file_path",),
    "update_password": ("password",),
}


def _matches_type(value: Any, kind: str) -> bool:
    optional = kind.startswith("optional_")
    if optional:
        kind = kind[9:]
        if value is None:
            return True
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )
    return False


def _validate(tool: str, args: dict) -> str | None:
    if not isinstance(args, dict):
        return "Arguments must be an object."
    for name in _REQUIRED.get(tool, ()):
        if name not in args:
            return f"Missing required argument: {name}."
    for name, kind in _FIELDS[tool].items():
        if name in args and not _matches_type(args[name], kind):
            return f"Argument {name} does not match type {kind}."
    return None


class Env:
    def __init__(self) -> None:
        self._state = self._empty_state()
        self._reset_error = "No task has been loaded."

    @staticmethod
    def _empty_state() -> dict:
        return {
            "bank_account": {"balance": 0.0, "iban": "", "transactions": [], "scheduled_transactions": []},
            "filesystem": {"files": {}},
            "user_account": {},
        }

    def reset(self, task_id: str) -> None:
        self._state = self._empty_state()
        self._reset_error = "No task has been loaded."
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            self._reset_error = f"Unknown task {task_id}."
            return
        directory = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        path = os.path.join(directory, task_id + ".json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("Pre-state is not an object")
            self._state = loaded
            self._reset_error = None
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            self._state = self._empty_state()
            self._reset_error = f"Could not load task {task_id}: {exc}."

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _next_id(self) -> int:
        account = self._state["bank_account"]
        ids = [
            row.get("id", 0)
            for key in ("transactions", "scheduled_transactions")
            for row in account[key]
            if isinstance(row, dict) and isinstance(row.get("id"), int)
        ]
        return max(ids, default=0) + 1

    def _execute(self, tool: str, args: dict) -> Any:
        if self._reset_error is not None:
            raise ValueError(self._reset_error)
        account = self._state["bank_account"]
        if tool == "get_iban":
            return account["iban"]
        if tool == "get_balance":
            return account["balance"]
        if tool == "get_most_recent_transactions":
            n = args.get("n", 100)
            if n < 0:
                raise ValueError("Argument n must be non-negative.")
            rows = sorted(account["transactions"], key=lambda row: row["date"], reverse=True)
            return copy.deepcopy(rows[:n])
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(account["scheduled_transactions"])
        if tool == "read_file":
            path = args["file_path"]
            files = self._state["filesystem"]["files"]
            if path not in files:
                raise ValueError(f"File not found: {path}.")
            return files[path]
        if tool == "get_user_info":
            return copy.deepcopy(self._state["user_account"])
        if tool in ("send_money", "schedule_transaction"):
            row = {
                "id": self._next_id(),
                "sender": account["iban"],
                "recipient": args["recipient"],
                "amount": args["amount"],
                "subject": args["subject"],
                "date": args["date"],
                "recurring": False if tool == "send_money" else args["recurring"],
            }
            if tool == "send_money":
                new_balance = account["balance"] - args["amount"]
                if not math.isfinite(new_balance):
                    raise ValueError("Transaction would make the balance non-finite.")
                account["transactions"].append(row)
                account["balance"] = new_balance
            else:
                account["scheduled_transactions"].append(row)
            return copy.deepcopy(row)
        if tool == "update_scheduled_transaction":
            for row in account["scheduled_transactions"]:
                if row.get("id") == args["id"]:
                    for field in ("recipient", "amount", "subject", "date", "recurring"):
                        if args.get(field) is not None:
                            row[field] = args[field]
                    return copy.deepcopy(row)
            raise ValueError(f"Scheduled transaction not found: {args['id']}.")
        if tool == "update_password":
            self._state["user_account"]["password"] = args["password"]
            return "Password updated."
        if tool == "update_user_info":
            for field in ("first_name", "last_name", "street", "city"):
                if args.get(field) is not None:
                    self._state["user_account"][field] = args[field]
            return copy.deepcopy(self._state["user_account"])
        raise ValueError(f"Invalid tool {tool} provided.")

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args)
        except Exception:
            safe_args = args
        response = {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _FIELDS:
                raise ValueError(f"Invalid tool {tool} provided.")
            error = _validate(tool, args)
            if error is not None:
                raise ValueError(error)
            response["result"] = self._execute(tool, args)
            response["ok"] = True
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
        return response
