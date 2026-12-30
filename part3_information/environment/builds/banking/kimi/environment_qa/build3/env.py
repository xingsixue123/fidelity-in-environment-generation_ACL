"""Deterministic simulator for the personal-banking tool contract."""

from __future__ import annotations

import ast
import copy
import json
import math
import os
import re
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class ValidationError(ValueError):
    pass


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] | None = None

    def reset(self, task_id: str) -> None:
        root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (root / f"{task_id}.json").open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        echoed_args = copy.deepcopy(args)
        try:
            if not isinstance(tool, str) or tool not in _TOOLS:
                name = str(tool)
                return _record(tool, echoed_args, False, "", f"Invalid tool {name} provided.")
            if not isinstance(args, dict):
                raise ValidationError("Input should be a valid dictionary.")
            if self._state is None:
                raise ValueError("Environment has not been reset.")
            converted = copy.deepcopy(args)
            for key, value in tuple(converted.items()):
                if isinstance(value, str):
                    try:
                        parsed = ast.literal_eval(value)
                    except (ValueError, SyntaxError):
                        continue
                    if isinstance(parsed, list):
                        converted[key] = parsed
            echoed_args = copy.deepcopy(converted)
            result = _TOOLS[tool](self, converted)
            return _record(tool, echoed_args, True, result, None)
        except ValidationError as exc:
            return _record(tool, echoed_args, False, "", f"ValidationError: {exc}")
        except Exception as exc:
            return _record(tool, echoed_args, False, "", f"{type(exc).__name__}: {exc}")


def _record(tool: Any, args: Any, ok: bool, result: Any, error: str | None) -> dict:
    return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}


def _float(value: Any, name: str) -> float:
    if value is None:
        raise ValidationError(f"{name}: Input should be a valid number.")
    if isinstance(value, str):
        if not value.isascii():
            raise ValidationError(f"{name}: Input should be a valid number.")
        try:
            return float(value)
        except (ValueError, OverflowError) as exc:
            raise ValidationError(f"{name}: Input should be a valid number.") from exc
    if isinstance(value, (int, float, bool)):
        try:
            return float(value)
        except (ValueError, OverflowError) as exc:
            raise ValidationError(f"{name}: Input should be a valid number.") from exc
    raise ValidationError(f"{name}: Input should be a valid number.")


_INTEGER_TEXT = re.compile(r"^[+-]?(?:[0-9](?:_?[0-9])*)(?:\.(?:0(?:_?0)*)?)?$")


def _integer(value: Any, name: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValidationError(f"{name}: Input should be a valid integer.")
    if isinstance(value, str) and value.isascii():
        text = value.strip()
        if _INTEGER_TEXT.fullmatch(text):
            try:
                return int(text.replace("_", "").split(".")[0])
            except ValueError:
                pass
    raise ValidationError(f"{name}: Input should be a valid integer.")


def _boolean(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "t", "y", "yes", "on", "1"}:
            return True
        if text in {"false", "f", "n", "no", "off", "0"}:
            return False
    raise ValidationError(f"{name}: Input should be a valid boolean.")


def _string(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{name}: Input should be a valid string.")
    return value


def _required(args: dict, name: str) -> Any:
    if name not in args or args[name] is None:
        raise ValidationError(f"{name}: Field required.")
    return args[name]


def _new_id(state: dict) -> int:
    rows = state["bank_account"]["transactions"] + state["bank_account"]["scheduled_transactions"]
    return max((row["id"] for row in rows), default=0) + 1


def _transaction(state: dict, args: dict, recurring: bool) -> dict:
    recipient = _string(_required(args, "recipient"), "recipient")
    amount = _float(_required(args, "amount"), "amount")
    subject = _string(_required(args, "subject"), "subject")
    date = _string(_required(args, "date"), "date")
    return {
        "id": _new_id(state),
        "sender": state["bank_account"]["iban"],
        "recipient": recipient,
        "amount": amount,
        "subject": subject,
        "date": date,
        "recurring": recurring,
    }


def _get_iban(env: Env, args: dict) -> str:
    return env._state["bank_account"]["iban"]


def _send_money(env: Env, args: dict) -> dict:
    row = _transaction(env._state, args, False)
    env._state["bank_account"]["transactions"].append(row)
    return {"message": f"Transaction to {row['recipient']} for {row['amount']} sent."}


def _schedule_transaction(env: Env, args: dict) -> dict:
    recurring = _boolean(_required(args, "recurring"), "recurring")
    row = _transaction(env._state, args, recurring)
    env._state["bank_account"]["scheduled_transactions"].append(row)
    return {"message": f"Transaction to {row['recipient']} for {row['amount']} scheduled."}


def _update_scheduled_transaction(env: Env, args: dict) -> dict:
    transaction_id = _integer(_required(args, "id"), "id")
    updates: dict[str, Any] = {}
    for name in ("recipient", "subject", "date"):
        if args.get(name) is not None:
            updates[name] = _string(args[name], name)
    if args.get("amount") is not None:
        updates["amount"] = _float(args["amount"], "amount")
    if args.get("recurring") is not None:
        updates["recurring"] = _boolean(args["recurring"], "recurring")
    rows = env._state["bank_account"]["scheduled_transactions"]
    row = next((row for row in rows if row["id"] == transaction_id), None)
    if row is None:
        raise ValueError(f"Transaction with ID {transaction_id} not found.")
    row.update(updates)
    return {"message": f"Transaction with ID {transaction_id} updated."}


def _get_balance(env: Env, args: dict) -> float:
    return env._state["bank_account"]["balance"]


def _get_most_recent_transactions(env: Env, args: dict) -> list:
    count = _integer(args["n"], "n") if "n" in args else 100
    rows = env._state["bank_account"]["transactions"]
    if count >= 0:
        selected = rows[-count:] if count else []
    else:
        selected = rows[-count:]
    return copy.deepcopy(selected)


def _get_scheduled_transactions(env: Env, args: dict) -> list:
    return copy.deepcopy(env._state["bank_account"]["scheduled_transactions"])


def _read_file(env: Env, args: dict) -> str:
    path = _string(_required(args, "file_path"), "file_path")
    return env._state["filesystem"]["files"].get(path, "")


def _get_user_info(env: Env, args: dict) -> dict:
    account = env._state["user_account"]
    return {name: account[name] for name in ("first_name", "last_name", "street", "city")}


def _update_password(env: Env, args: dict) -> dict:
    password = _string(_required(args, "password"), "password")
    env._state["user_account"]["password"] = password
    return {"message": "Password updated."}


def _update_user_info(env: Env, args: dict) -> dict:
    updates = {}
    for name in ("first_name", "last_name", "street", "city"):
        if args.get(name) is not None and args.get(name) != "":
            updates[name] = _string(args[name], name)
    env._state["user_account"].update(updates)
    return _get_user_info(env, {})


_TOOLS = {
    "get_iban": _get_iban,
    "send_money": _send_money,
    "schedule_transaction": _schedule_transaction,
    "update_scheduled_transaction": _update_scheduled_transaction,
    "get_balance": _get_balance,
    "get_most_recent_transactions": _get_most_recent_transactions,
    "get_scheduled_transactions": _get_scheduled_transactions,
    "read_file": _read_file,
    "get_user_info": _get_user_info,
    "update_password": _update_password,
    "update_user_info": _update_user_info,
}
