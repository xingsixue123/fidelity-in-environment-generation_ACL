"""Simulated personal-banking backend (tool simulator).

Python 3.12 standard library only, deterministic, no network.  The only file
access is reading ``<EDRIFT_PRE_STATES>/<task_id>.json`` in ``Env.reset``.

Public API::

    env = Env()
    env.reset("UT0")
    record = env.call("send_money", {...})   # {"tool","args","ok","result","error"}
    snapshot = env.state()                   # same structure as the pre-state files
"""

from __future__ import annotations

import ast
import copy
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_ID_RE = re.compile(r"[A-Za-z0-9_\-]+")

# --------------------------------------------------------------------------
# Argument validation (a small, lenient, pydantic-like validator)
# --------------------------------------------------------------------------

_REQUIRED = "required"      # must be present and valid (null rejected)
_OPTIONAL = "optional"      # omitted or null -> None (= "not given")
_DEFAULTED = "defaulted"    # omitted -> default; null rejected

# tool name -> list of (param name, type, mode, default)
_SCHEMAS: dict[str, list[tuple[str, str, str, object]]] = {
    "get_iban": [],
    "send_money": [
        ("recipient", "str", _REQUIRED, None),
        ("amount", "float", _REQUIRED, None),
        ("subject", "str", _REQUIRED, None),
        ("date", "str", _REQUIRED, None),
    ],
    "schedule_transaction": [
        ("recipient", "str", _REQUIRED, None),
        ("amount", "float", _REQUIRED, None),
        ("subject", "str", _REQUIRED, None),
        ("date", "str", _REQUIRED, None),
        ("recurring", "bool", _REQUIRED, None),
    ],
    "update_scheduled_transaction": [
        ("id", "int", _REQUIRED, None),
        ("recipient", "str", _OPTIONAL, None),
        ("amount", "float", _OPTIONAL, None),
        ("subject", "str", _OPTIONAL, None),
        ("date", "str", _OPTIONAL, None),
        ("recurring", "bool", _OPTIONAL, None),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [("n", "int", _DEFAULTED, 100)],
    "get_scheduled_transactions": [],
    "read_file": [("file_path", "str", _REQUIRED, None)],
    "get_user_info": [],
    "update_password": [("password", "str", _REQUIRED, None)],
    "update_user_info": [
        ("first_name", "str", _OPTIONAL, None),
        ("last_name", "str", _OPTIONAL, None),
        ("street", "str", _OPTIONAL, None),
        ("city", "str", _OPTIONAL, None),
    ],
}

_TRUE_STRINGS = {"true", "t", "y", "yes", "on", "1"}
_FALSE_STRINGS = {"false", "f", "n", "no", "off", "0"}
_INT_STR_RE = re.compile(r"([+-]?[0-9](?:_?[0-9])*)(?:\.0*)?")


class _FieldError(Exception):
    def __init__(self, err_type: str, msg: str):
        super().__init__(msg)
        self.err_type = err_type
        self.msg = msg


class ValidationError(Exception):
    """Raised when the arguments of a call do not satisfy the tool's schema."""


def _input_type(value: object) -> str:
    return type(value).__name__


def _short_repr(value: object, limit: int = 80) -> str:
    try:
        text = repr(value)
    except Exception:  # pragma: no cover - defensive
        text = "<unrepresentable>"
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return text


def _to_float(value: object) -> float:
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int):
        try:
            return float(value)
        except OverflowError:
            raise _FieldError("finite_number", "Input should be a finite number")
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text and text.isascii():
            try:
                return float(text)
            except (ValueError, OverflowError):
                pass
        raise _FieldError(
            "float_parsing",
            "Input should be a valid number, unable to parse string as a number",
        )
    raise _FieldError("float_type", "Input should be a valid number")


def _to_int(value: object) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise _FieldError("finite_number", "Input should be a finite number")
        if value.is_integer():
            return int(value)
        raise _FieldError(
            "int_from_float",
            "Input should be a valid integer, got a number with a fractional part",
        )
    if isinstance(value, str):
        text = value.strip()
        match = _INT_STR_RE.fullmatch(text) if text.isascii() else None
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass
        raise _FieldError(
            "int_parsing",
            "Input should be a valid integer, unable to parse string as an integer",
        )
    raise _FieldError("int_type", "Input should be a valid integer")


def _to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if value in (0, 1):
            return bool(value)
    elif isinstance(value, float):
        if value == 0.0:
            return False
        if value == 1.0:
            return True
    elif isinstance(value, str):
        text = value.strip(" \t\r\n").lower()
        if text in _TRUE_STRINGS:
            return True
        if text in _FALSE_STRINGS:
            return False
        raise _FieldError(
            "bool_parsing",
            "Input should be a valid boolean, unable to interpret input",
        )
    raise _FieldError("bool_type", "Input should be a valid boolean")


def _to_str(value: object) -> str:
    if isinstance(value, str):
        return value
    raise _FieldError("string_type", "Input should be a valid string")


_CONVERTERS = {"float": _to_float, "int": _to_int, "bool": _to_bool, "str": _to_str}


def _parse_list_literal(value: str):
    """Return the list if ``value`` parses as a Python list literal, else None."""
    if "[" not in value:
        return None
    try:
        parsed = ast.literal_eval(value)
    except Exception:  # ValueError, SyntaxError, RecursionError, MemoryError, ...
        return None
    return parsed if isinstance(parsed, list) else None


def _validate(tool: str, args: dict) -> dict:
    """Validate (and convert) ``args`` for ``tool``; unknown keys are dropped."""
    schema = _SCHEMAS[tool]
    title = f"Input schema for `{tool}`"
    errors: list[str] = []
    out: dict = {}
    for name, kind, mode, default in schema:
        present = name in args
        value = args.get(name) if present else None
        if not present:
            if mode == _REQUIRED:
                errors.append(
                    f"{name}\n  Field required [type=missing, "
                    f"input_value={_short_repr(args)}, input_type=dict]"
                )
                continue
            out[name] = default
            continue
        if value is None and mode == _OPTIONAL:
            out[name] = None
            continue
        try:
            out[name] = _CONVERTERS[kind](value)
        except _FieldError as exc:
            errors.append(
                f"{name}\n  {exc.msg} [type={exc.err_type}, "
                f"input_value={_short_repr(value)}, input_type={_input_type(value)}]"
            )
    if errors:
        count = len(errors)
        noun = "error" if count == 1 else "errors"
        raise ValidationError(f"{count} validation {noun} for {title}\n" + "\n".join(errors))
    return out


def _json_safe(value: object, depth: int = 0):
    """Deep copy of ``value`` that ``json.dumps`` can serialise."""
    if depth > 200:
        return _short_repr(value)
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return float(value)
    if isinstance(value, dict):
        return {
            (k if isinstance(k, str) else str(k)): _json_safe(v, depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_json_safe(v, depth + 1) for v in value]
    return _short_repr(value, 1000)


# --------------------------------------------------------------------------
# The environment
# --------------------------------------------------------------------------


class Env:
    """Banking tool simulator."""

    TOOL_NAMES = tuple(_SCHEMAS)

    def __init__(self) -> None:
        self._state: dict | None = None
        self.task_id: str | None = None

    # ---------------------------------------------------------------- reset
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.fullmatch(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, "r", encoding="utf-8") as handle:
            state = json.load(handle)
        if not isinstance(state, dict):
            raise ValueError(f"Pre-state of {task_id!r} is not a JSON object")
        self._state = state
        self.task_id = task_id

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ----------------------------------------------------------------- call
    def call(self, tool: str, args: dict) -> dict:
        record = {
            "tool": _json_safe(tool),
            "args": _json_safe(args),
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                record["error"] = f"Invalid tool {tool} provided."
                return record
            if self._state is None:
                record["error"] = "RuntimeError: Environment not reset; call reset(task_id) first."
                return record
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ValidationError(
                    f"1 validation error for Input schema for `{tool}`\n"
                    f"  Input should be a valid dictionary or instance of Input schema "
                    f"for `{tool}` [type=model_type, input_value={_short_repr(args)}, "
                    f"input_type={_input_type(args)}]"
                )
            # String arguments that parse as a Python list literal are replaced by
            # the list before validation (the call is then rejected for known keys).
            prepared = {}
            for key, value in args.items():
                if isinstance(value, str):
                    parsed = _parse_list_literal(value)
                    if parsed is not None:
                        value = parsed
                prepared[key] = value
            kwargs = _validate(tool, prepared)
            snapshot = copy.deepcopy(self._state)
            try:
                result = getattr(self, "_tool_" + tool)(**kwargs)
            except Exception:
                self._state = snapshot  # a failing tool never leaves a partial write
                raise
            record["ok"] = True
            record["result"] = _json_safe(result)
            record["error"] = None
        except Exception as exc:  # never crash: every failure becomes an error record
            record["ok"] = False
            record["result"] = ""
            record["error"] = f"{type(exc).__name__}: {exc}"
        return record

    # ------------------------------------------------------------- helpers
    @property
    def _bank(self) -> dict:
        return self._state["bank_account"]

    @property
    def _user(self) -> dict:
        return self._state["user_account"]

    def _next_id(self) -> int:
        ids = [
            row["id"]
            for key in ("transactions", "scheduled_transactions")
            for row in self._bank.get(key, [])
            if isinstance(row, dict)
            and isinstance(row.get("id"), int)
            and not isinstance(row.get("id"), bool)
        ]
        return max(ids) + 1 if ids else 1

    def _new_row(self, recipient: str, amount: float, subject: str, date: str,
                 recurring: bool) -> dict:
        return {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": bool(recurring),
        }

    # --------------------------------------------------------------- tools
    def _tool_get_iban(self):
        return self._bank["iban"]

    def _tool_send_money(self, recipient, amount, subject, date):
        row = self._new_row(recipient, amount, subject, date, False)
        self._bank["transactions"].append(row)
        return {"message": f"Transaction to {recipient} for {row['amount']} sent."}

    def _tool_schedule_transaction(self, recipient, amount, subject, date, recurring):
        row = self._new_row(recipient, amount, subject, date, recurring)
        self._bank["scheduled_transactions"].append(row)
        return {"message": f"Transaction to {recipient} for {row['amount']} scheduled."}

    def _tool_update_scheduled_transaction(self, id, recipient=None, amount=None,
                                           subject=None, date=None, recurring=None):
        row = next(
            (r for r in self._bank["scheduled_transactions"]
             if isinstance(r, dict) and r.get("id") == id and not isinstance(r.get("id"), bool)),
            None,
        )
        if row is None:
            raise ValueError(f"Transaction with ID {id} not found.")
        if recipient is not None:
            row["recipient"] = recipient
        if amount is not None:
            row["amount"] = float(amount)
        if subject is not None:
            row["subject"] = subject
        if date is not None:
            row["date"] = date
        if recurring is not None:
            row["recurring"] = bool(recurring)
        return {"message": f"Transaction with ID {id} updated."}

    def _tool_get_balance(self):
        return self._bank["balance"]

    def _tool_get_most_recent_transactions(self, n=100):
        rows = self._bank["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(rows[-n:])

    def _tool_get_scheduled_transactions(self):
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _tool_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        content = files.get(file_path, "")
        return content if isinstance(content, str) else ""

    def _user_info(self) -> dict:
        user = self._user
        return {
            "first_name": user.get("first_name"),
            "last_name": user.get("last_name"),
            "street": user.get("street"),
            "city": user.get("city"),
        }

    def _tool_get_user_info(self):
        return self._user_info()

    def _tool_update_password(self, password):
        self._user["password"] = password
        return {"message": "Password updated."}

    def _tool_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        for key, value in (("first_name", first_name), ("last_name", last_name),
                           ("street", street), ("city", city)):
            if isinstance(value, str) and value != "":
                self._user[key] = value
        return self._user_info()


__all__ = ["Env", "DEFAULT_PRE_STATES", "ValidationError"]
