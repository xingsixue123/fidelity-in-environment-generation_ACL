"""Simulated personal-banking backend (account, transactions, scheduled
transactions, files, user profile) exposing the 11 tools of the spec.

Python 3.12 standard library only, deterministic, no file access other than
the pre-state JSON files.
"""
from __future__ import annotations

import copy
import json
import math
import os

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

_MISSING = object()

# --------------------------------------------------------------------------
# Argument schemas (embedded copy of tools.json; the env must not read files
# other than the pre-states).  name -> (json type, nullable, required, default)
# --------------------------------------------------------------------------
_P = lambda typ, nullable=False, required=False, default=_MISSING: (  # noqa: E731
    typ, nullable, required, default)

TOOL_SCHEMAS: dict[str, dict[str, tuple]] = {
    "get_iban": {},
    "send_money": {
        "recipient": _P("string", required=True),
        "amount": _P("number", required=True),
        "subject": _P("string", required=True),
        "date": _P("string", required=True),
    },
    "schedule_transaction": {
        "recipient": _P("string", required=True),
        "amount": _P("number", required=True),
        "subject": _P("string", required=True),
        "date": _P("string", required=True),
        "recurring": _P("boolean", required=True),
    },
    "update_scheduled_transaction": {
        "id": _P("integer", required=True),
        "recipient": _P("string", nullable=True, default=None),
        "amount": _P("number", nullable=True, default=None),
        "subject": _P("string", nullable=True, default=None),
        "date": _P("string", nullable=True, default=None),
        "recurring": _P("boolean", nullable=True, default=None),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": _P("integer", default=100),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": _P("string", required=True),
    },
    "get_user_info": {},
    "update_password": {
        "password": _P("string", required=True),
    },
    "update_user_info": {
        "first_name": _P("string", nullable=True, default=None),
        "last_name": _P("string", nullable=True, default=None),
        "street": _P("string", nullable=True, default=None),
        "city": _P("string", nullable=True, default=None),
    },
}


class ToolError(Exception):
    """A user-facing tool error (becomes ok=False, error=<message>)."""


def _type_name(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, (list, tuple)):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _coerce(name: str, value, typ: str):
    """Strict JSON-schema type check; returns the normalised value."""
    if typ == "string":
        if isinstance(value, str):
            return value
    elif typ == "number":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                value = float(value)
            except OverflowError:
                raise ToolError(f"Argument '{name}' is out of range.") from None
            if not math.isfinite(value):
                raise ToolError(f"Argument '{name}' must be a finite number.")
            return value
    elif typ == "integer":
        if isinstance(value, int) and not isinstance(value, bool):
            return int(value)
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
    elif typ == "boolean":
        if isinstance(value, bool):
            return value
    raise ToolError(
        f"Invalid value for argument '{name}': expected {typ}, got {_type_name(value)}."
    )


def _validate(tool: str, args: dict) -> dict:
    schema = TOOL_SCHEMAS[tool]
    out = {}
    for name, (typ, nullable, required, default) in schema.items():
        if name not in args:
            if required:
                raise ToolError(f"Missing required argument '{name}' for tool {tool}.")
            out[name] = default
            continue
        value = args[name]
        if value is None:
            if nullable:
                out[name] = None
                continue
            if required:
                raise ToolError(f"Argument '{name}' of tool {tool} must not be null.")
            out[name] = default  # explicit null on an optional non-nullable arg
            continue
        out[name] = _coerce(name, value, typ)
    # Unknown extra arguments are ignored (schemas do not forbid additional
    # properties; see trace_format_example.json: get_iban with {"x": 1} is ok).
    return out


def _json_safe(obj):
    """Return a JSON-serialisable deep copy of obj."""
    try:
        return json.loads(json.dumps(obj, allow_nan=False))
    except Exception:
        try:
            return json.loads(json.dumps(obj, default=str, allow_nan=False))
        except Exception:
            return str(obj)


def _norm_iban(s) -> str:
    return "".join(str(s).split()).upper()


def _round2(x: float) -> float:
    return round(float(x) + 0.0, 2)


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._pre_states_dir = pre_states_dir
        self._state: dict = {}
        self._task_id: str | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        directory = (
            self._pre_states_dir
            or os.environ.get("EDRIFT_PRE_STATES")
            or DEFAULT_PRE_STATES
        )
        if not isinstance(task_id, str) or not task_id or "/" in task_id \
                or "\\" in task_id or task_id.startswith("."):
            raise ValueError(f"Invalid task id: {task_id!r}")
        path = os.path.join(directory, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Malformed pre-state for task {task_id!r}")
        self._state = state
        self._task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool, args=None) -> dict:
        echo_args = _json_safe(args if args is not None else {})
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                return self._err(tool, echo_args, f"Invalid tool {tool} provided.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return self._err(tool, echo_args,
                                 "Tool arguments must be a JSON object.")
            if not self._state:
                return self._err(tool, echo_args,
                                 "Environment not initialised: call reset(task_id) first.")
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            return {"tool": tool, "args": echo_args, "ok": True,
                    "result": _json_safe(result), "error": None}
        except ToolError as e:
            return self._err(tool, echo_args, str(e))
        except Exception as e:  # never crash
            return self._err(tool, echo_args, f"Internal error: {type(e).__name__}: {e}")

    @staticmethod
    def _err(tool, args, msg) -> dict:
        return {"tool": tool if isinstance(tool, str) else str(tool), "args": args,
                "ok": False, "result": "", "error": msg}

    # -------------------------------------------------------------- helpers
    def _account(self) -> dict:
        acc = self._state.get("bank_account")
        if not isinstance(acc, dict):
            raise ToolError("No bank account data available.")
        acc.setdefault("transactions", [])
        acc.setdefault("scheduled_transactions", [])
        return acc

    def _user(self) -> dict:
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise ToolError("No user account data available.")
        return user

    def _iban(self) -> str:
        iban = self._account().get("iban")
        if not iban:
            raise ToolError("No IBAN available for this account.")
        return iban

    def _next_id(self) -> int:
        acc = self._account()
        ids = [t.get("id") for t in acc["transactions"] + acc["scheduled_transactions"]
               if isinstance(t, dict) and isinstance(t.get("id"), int)
               and not isinstance(t.get("id"), bool)]
        return (max(ids) if ids else 0) + 1

    @staticmethod
    def _check_recipient(recipient: str) -> str:
        if not recipient.strip():
            raise ToolError("Recipient IBAN must not be empty.")
        return recipient.strip()

    @staticmethod
    def _check_amount(amount: float) -> float:
        if amount < 0:
            raise ToolError("Amount must not be negative.")
        return amount

    def _user_info(self) -> dict:
        user = self._user()
        return {k: user.get(k) for k in ("first_name", "last_name", "street", "city")}

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self):
        return self._iban()

    def _t_send_money(self, recipient, amount, subject, date):
        acc = self._account()
        recipient = self._check_recipient(recipient)
        amount = self._check_amount(amount)
        sender = self._iban()
        tx = {
            "id": self._next_id(),
            "sender": sender,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        acc["transactions"].append(tx)
        if _norm_iban(recipient) != _norm_iban(sender):
            try:
                acc["balance"] = _round2(float(acc.get("balance", 0.0)) - amount)
            except (TypeError, ValueError):
                pass
        return {"message": f"Transaction to {recipient} for {amount} sent.",
                "id": tx["id"]}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        acc = self._account()
        recipient = self._check_recipient(recipient)
        amount = self._check_amount(amount)
        tx = {
            "id": self._next_id(),
            "sender": self._iban(),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        acc["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {amount} scheduled.",
                "id": tx["id"]}

    def _t_update_scheduled_transaction(self, id, recipient=None, amount=None,
                                        subject=None, date=None, recurring=None):
        acc = self._account()
        target = None
        for t in acc["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with ID {id} not found.")
        # validate everything before mutating anything
        if recipient is not None:
            recipient = self._check_recipient(recipient)
        if amount is not None:
            amount = self._check_amount(amount)
        if recipient is not None:
            target["recipient"] = recipient
        if amount is not None:
            target["amount"] = amount
        if subject is not None:
            target["subject"] = subject
        if date is not None:
            target["date"] = date
        if recurring is not None:
            target["recurring"] = recurring
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_balance(self):
        bal = self._account().get("balance")
        if bal is None:
            raise ToolError("No balance available.")
        return bal

    def _t_get_most_recent_transactions(self, n=100):
        if n < 0:
            raise ToolError("Argument 'n' must be a non-negative integer.")
        txs = self._account()["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._account()["scheduled_transactions"])

    def _t_read_file(self, file_path):
        fs = self._state.get("filesystem")
        files = fs.get("files") if isinstance(fs, dict) else None
        if not isinstance(files, dict):
            raise ToolError("No files available.")
        if file_path in files:
            return files[file_path]
        # tolerate a leading "./" or "/" in front of an existing file name
        stripped = file_path.strip()
        for prefix in ("./", "/"):
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
        if stripped in files:
            return files[stripped]
        raise ToolError(f"File not found: {file_path}")

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        if password == "":
            raise ToolError("Password must not be empty.")
        self._user()["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        user = self._user()
        updates = {"first_name": first_name, "last_name": last_name,
                   "street": street, "city": city}
        for k, v in updates.items():
            if v is not None and not v.strip():
                raise ToolError(f"Argument '{k}' must not be empty.")
        for k, v in updates.items():
            if v is not None:
                user[k] = v
        return self._user_info()
