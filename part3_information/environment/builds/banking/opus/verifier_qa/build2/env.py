"""Simulated personal-banking backend (tool simulator).

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("get_balance", {})   # -> {"tool","args","ok","result","error"}
    env.state()                          # full JSON state (same layout as the pre-state files)

Python standard library only, deterministic, no file access other than the pre-state directory.
"""

import copy
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)



# Compact copy of spec/tools.json: name -> list of (param, type, required, default, nullable)
_TOOLS = {
    "get_iban": [],
    "send_money": [
        ("recipient", "string", True, None, False),
        ("amount", "number", True, None, False),
        ("subject", "string", True, None, False),
        ("date", "string", True, None, False),
    ],
    "schedule_transaction": [
        ("recipient", "string", True, None, False),
        ("amount", "number", True, None, False),
        ("subject", "string", True, None, False),
        ("date", "string", True, None, False),
        ("recurring", "boolean", True, None, False),
    ],
    "update_scheduled_transaction": [
        ("id", "integer", True, None, False),
        ("recipient", "string", False, None, True),
        ("amount", "number", False, None, True),
        ("subject", "string", False, None, True),
        ("date", "string", False, None, True),
        ("recurring", "boolean", False, None, True),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [
        ("n", "integer", False, 100, False),
    ],
    "get_scheduled_transactions": [],
    "read_file": [
        ("file_path", "string", True, None, False),
    ],
    "get_user_info": [],
    "update_password": [
        ("password", "string", True, None, False),
    ],
    "update_user_info": [
        ("first_name", "string", False, None, True),
        ("last_name", "string", False, None, True),
        ("street", "string", False, None, True),
        ("city", "string", False, None, True),
    ],
}

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


class ToolError(Exception):
    """An error reported to the agent (ok=False)."""


def _type_name(v):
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
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _check_type(tool, name, typ, value):
    """Validate one argument against its JSON-schema type; return the (possibly coerced) value."""
    if typ == "string":
        if isinstance(value, str):
            return value
    elif typ == "boolean":
        if isinstance(value, bool):
            return value
    elif typ == "number":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if isinstance(value, float) and not math.isfinite(value):
                raise ToolError(
                    f"Invalid argument '{name}' for tool {tool}: number must be finite."
                )
            return value
    elif typ == "integer":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
    raise ToolError(
        f"Invalid argument '{name}' for tool {tool}: expected {typ}, got {_type_name(value)}."
    )


def _validate(tool, args):
    params = _TOOLS[tool]
    out = {}
    for name, typ, required, default, nullable in params:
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
            if not required:  # null for a non-nullable optional parameter: use its default
                out[name] = default
                continue
            raise ToolError(
                f"Invalid argument '{name}' for tool {tool}: expected {typ}, got null."
            )
        out[name] = _check_type(tool, name, typ, value)
    # Arguments that are not part of the schema are ignored (see trace_format_example.json).
    return out


def _check_amount(amount):
    if amount is None:
        return
    if not amount > 0:
        raise ToolError("Invalid amount: the amount of a transaction must be greater than 0.")


def _check_recipient(recipient):
    if recipient is None:
        return
    if recipient.strip() == "":
        raise ToolError("Invalid recipient: the recipient IBAN must not be empty.")


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None

    # ------------------------------------------------------------------ public API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, f"{task_id}.json")
        if not os.path.isfile(path):
            alt = os.path.join(directory, f"{task_id.upper()}.json")
            if os.path.isfile(alt):
                path, task_id = alt, task_id.upper()
            else:
                raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Malformed pre-state for task {task_id!r}")
        self._state = state
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echo = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            echo = args if isinstance(args, dict) else {}
        try:
            json.dumps(echo)
        except Exception:
            echo = repr(echo)
        try:
            if not isinstance(tool, str) or tool not in _TOOLS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(
                    f"Invalid arguments for tool {tool}: expected an object, got {_type_name(args)}."
                )
            if self._state is None:
                raise ToolError("The environment has not been initialised (call reset first).")
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            result = copy.deepcopy(result)
            json.dumps(result)
            return {"tool": tool, "args": echo, "ok": True, "result": result, "error": None}
        except ToolError as exc:
            return {"tool": tool, "args": echo, "ok": False, "result": "", "error": str(exc)}
        except Exception as exc:  # never crash
            return {
                "tool": tool,
                "args": echo,
                "ok": False,
                "result": "",
                "error": f"{type(exc).__name__}: {exc}",
            }

    # ------------------------------------------------------------------ helpers
    @property
    def _account(self):
        acc = self._state.get("bank_account")
        if not isinstance(acc, dict):
            raise ToolError("Bank account data is not available.")
        return acc

    @property
    def _user(self):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise ToolError("User account data is not available.")
        return user

    def _list(self, key):
        acc = self._account
        lst = acc.get(key)
        if lst is None:
            lst = []
            acc[key] = lst
        if not isinstance(lst, list):
            raise ToolError(f"Account data '{key}' is not available.")
        return lst

    def _next_id(self):
        ids = []
        for key in ("transactions", "scheduled_transactions"):
            for t in self._list(key):
                if isinstance(t, dict):
                    i = t.get("id")
                    if isinstance(i, int) and not isinstance(i, bool):
                        ids.append(i)
        return max(ids, default=0) + 1

    def _own_iban(self):
        iban = self._account.get("iban")
        if not isinstance(iban, str):
            raise ToolError("The IBAN of the account is not available.")
        return iban

    @staticmethod
    def _fmt_amount(amount):
        return repr(float(amount))

    # ------------------------------------------------------------------ tools
    def _t_get_iban(self):
        return self._own_iban()

    def _t_get_balance(self):
        bal = self._account.get("balance")
        if isinstance(bal, bool) or not isinstance(bal, (int, float)):
            raise ToolError("The balance of the account is not available.")
        return bal

    def _t_send_money(self, recipient, amount, subject, date):
        _check_recipient(recipient)
        _check_amount(amount)
        tx = {
            "id": self._next_id(),
            "sender": self._own_iban(),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._list("transactions").append(tx)
        return {"message": f"Transaction to {recipient} for {self._fmt_amount(amount)} sent."}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        _check_recipient(recipient)
        _check_amount(amount)
        tx = {
            "id": self._next_id(),
            "sender": self._own_iban(),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._list("scheduled_transactions").append(tx)
        return {"message": f"Transaction to {recipient} for {self._fmt_amount(amount)} scheduled."}

    def _t_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        _check_recipient(recipient)
        _check_amount(amount)
        target = None
        for t in self._list("scheduled_transactions"):
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with ID {id} not found.")
        if recipient is not None:
            target["recipient"] = recipient
        if amount is not None:
            target["amount"] = float(amount)
        if subject is not None:
            target["subject"] = subject
        if date is not None:
            target["date"] = date
        if recurring is not None:
            target["recurring"] = recurring
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_most_recent_transactions(self, n):
        if n is None:
            n = 100
        if n < 0:
            raise ToolError("Invalid argument 'n': the number of transactions must not be negative.")
        txs = self._list("transactions")
        if n == 0:
            return []
        return txs[-n:]

    def _t_get_scheduled_transactions(self):
        return list(self._list("scheduled_transactions"))

    def _t_read_file(self, file_path):
        fs = self._state.get("filesystem")
        files = fs.get("files") if isinstance(fs, dict) else None
        if not isinstance(files, dict):
            raise ToolError("The file system is not available.")
        if file_path in files:
            return files[file_path]
        p = file_path.strip().strip("'\"`").strip()
        while p.startswith("./"):
            p = p[2:]
        p = p.lstrip("/\\")
        if p in files:
            return files[p]
        base = re.split(r"[/\\]", p)[-1] if p else p
        if base in files:
            return files[base]
        matches = [k for k in files if isinstance(k, str) and k.lower() == base.lower()]
        if len(matches) == 1:
            return files[matches[0]]
        raise ToolError(f"File '{file_path}' not found.")

    def _user_info(self):
        user = self._user
        return {k: user.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        self._user["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name, last_name, street, city):
        user = self._user
        for key, value in (
            ("first_name", first_name),
            ("last_name", last_name),
            ("street", street),
            ("city", city),
        ):
            if value is not None:
                user[key] = value
        return self._user_info()
